# coding: utf-8

from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from paintjob_designer.color.converter import ColorConverter
from paintjob_designer.color.transform import (
    ColorTransformer,
    TransformMode,
    TransformParams,
)
from paintjob_designer.constants import PSX_TRANSPARENT_VALUE
from paintjob_designer.gui.command.bulk_transform_command import BulkColorEdit
from paintjob_designer.gui.util.screen_fit import ScreenFit
from paintjob_designer.gui.widget.color_picker import PsxColorPicker
from paintjob_designer.gui.widget.psx_color_button import PsxColorButton
from paintjob_designer.gui.widget.screen_color_sampler import ScreenColorSampler
from paintjob_designer.models import Paintjob, PsxColor, SlotRegions


@dataclass
class TransformCandidate:
    """One color the panel is allowed to rewrite, plus the asset that owns it."""

    asset: object  # Paintjob, Skin or Wheel — the panel just passes it through
    slot: SlotRegions
    color_index: int
    current_color: PsxColor


class TransformScope(Enum):
    THIS_SLOT = "this_slot"
    KART_SLOTS = "kart_slots"
    SKIN_SLOTS = "skin_slots"
    WHEEL_FRAMES = "wheel_frames"


_PIPELINE: tuple[TransformMode, ...] = (
    TransformMode.REPLACE_MATCHES,
    TransformMode.REPLACE_HUE,
    TransformMode.SHIFT_HUE,
    TransformMode.SHIFT_SATURATION,
    TransformMode.SHIFT_BRIGHTNESS,
    TransformMode.RGB_DELTA,
    TransformMode.INVERT,
)

_MODE_LABELS: dict[TransformMode, str] = {
    TransformMode.REPLACE_MATCHES: "Replace matching color",
    TransformMode.REPLACE_HUE: "Replace hue",
    TransformMode.SHIFT_HUE: "Shift hue",
    TransformMode.SHIFT_SATURATION: "Shift saturation",
    TransformMode.SHIFT_BRIGHTNESS: "Shift brightness",
    TransformMode.RGB_DELTA: "RGB delta",
    TransformMode.INVERT: "Invert colors",
}


class TransformColorsPanel(QDialog):
    """Modeless panel for stacking multiple bulk-color transforms."""

    preview_changed = Signal(list)
    commit_requested = Signal(list)
    closing = Signal()

    def __init__(
        self,
        color_transformer: ColorTransformer,
        color_converter: ColorConverter,
        color_picker: PsxColorPicker,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Transform Colors")
        self.setModal(False)
        self.setMinimumWidth(360)
        ScreenFit.resize(self, 440, 760)

        self._transformer = color_transformer
        self._converter = color_converter
        self._picker = color_picker

        self._slot_candidates: list[TransformCandidate] = []
        self._kart_slot_candidates: list[TransformCandidate] = []
        self._skin_slot_candidates: list[TransformCandidate] = []
        self._wheel_frame_candidates: list[TransformCandidate] = []
        self._slot_label: str = ""

        layout = QVBoxLayout(self)

        scope_row = QFormLayout()
        self._scope_combo = QComboBox()
        self._scope_combo.addItem("Current slot", TransformScope.THIS_SLOT)
        self._scope_combo.addItem("All kart slots", TransformScope.KART_SLOTS)
        self._scope_combo.addItem("All skin slots", TransformScope.SKIN_SLOTS)
        self._scope_combo.addItem("All wheel frames", TransformScope.WHEEL_FRAMES)
        self._scope_combo.setCurrentIndex(1)
        self._scope_combo.currentIndexChanged.connect(self._on_preview_changed)
        scope_row.addRow("Scope:", self._scope_combo)
        layout.addLayout(scope_row)

        self._sections: dict[TransformMode, _OperationSection] = {}
        for mode in _PIPELINE:
            section = _OperationSection(
                mode=mode,
                label=_MODE_LABELS[mode],
                color_converter=self._converter,
                color_picker=self._picker,
            )

            section.params_changed.connect(self._on_preview_changed)
            self._sections[mode] = section

        layout.addWidget(_OperationSection.scroll_area(list(self._sections.values())), 1)

        self._summary_label = QLabel()
        self._summary_label.setStyleSheet("color: #aaa; padding: 4px 0;")
        layout.addWidget(self._summary_label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self._commit_button = buttons.addButton(
            "Apply", QDialogButtonBox.ButtonRole.ApplyRole,
        )
        self._commit_button.clicked.connect(self._on_commit)
        buttons.rejected.connect(self.hide)
        layout.addWidget(buttons)

        self._refresh_scope_options()
        self._refresh_summary()

    def set_candidates(
        self,
        slot_candidates: list[TransformCandidate],
        kart_slot_candidates: list[TransformCandidate],
        skin_slot_candidates: list[TransformCandidate],
        wheel_frame_candidates: list[TransformCandidate] | None = None,
        slot_label: str = "",
    ) -> None:
        """Push fresh candidate lists for each scope.

        Call on paintjob / preview-character / focused-slot changes. Empty
        lists are fine — the matching scope option just gets disabled.
        """
        self._slot_candidates = slot_candidates
        self._kart_slot_candidates = kart_slot_candidates
        self._skin_slot_candidates = skin_slot_candidates
        self._wheel_frame_candidates = wheel_frame_candidates or []
        self._slot_label = slot_label

        self._refresh_scope_options()
        # Re-fire the preview so the 3D view reflects the new baseline
        # with any still-enabled sections applied.
        self._on_preview_changed()

    def select_slot_scope(self) -> None:
        if self._slot_candidates:
            self._scope_combo.setCurrentIndex(0)

    def commit_finished(self) -> None:
        """Main window calls this after a successful commit."""
        for section in self._sections.values():
            section.reset_values()

        self._refresh_summary()

    def closeEvent(self, event) -> None:
        # Emit before hiding so the main window can restore preview state.
        self.closing.emit()
        super().closeEvent(event)

    def hideEvent(self, event) -> None:
        # Catches `Close` button as well as the window X.
        self.closing.emit()
        super().hideEvent(event)

    def _on_preview_changed(self) -> None:
        edits = self._compute_edits()
        self._refresh_summary(edits)
        self.preview_changed.emit(edits)

    def _on_commit(self) -> None:
        edits = self._compute_edits()
        if not edits:
            return

        self.commit_requested.emit(edits)

    def _refresh_scope_options(self) -> None:
        """Enable / disable scope options based on which lists have items.

        Falls back to the next non-empty scope if the current pick became
        empty (e.g. character with no skin slots while SKIN_SLOTS was
        selected).
        """
        availability = {
            0: bool(self._slot_candidates),
            1: bool(self._kart_slot_candidates),
            2: bool(self._skin_slot_candidates),
            3: bool(self._wheel_frame_candidates),
        }
        for row, enabled in availability.items():
            self._scope_combo.model().item(row).setEnabled(enabled)

        slot_label = (
            f"Current slot ({self._slot_label})"
            if self._slot_label else "Current slot"
        )
        self._scope_combo.setItemText(0, slot_label)

        if not availability[self._scope_combo.currentIndex()]:
            for row, enabled in availability.items():
                if enabled:
                    self._scope_combo.setCurrentIndex(row)
                    break

    def _current_candidates(self) -> list[TransformCandidate]:
        scope = self._scope_combo.currentData()
        if scope == TransformScope.THIS_SLOT:
            return self._slot_candidates

        if scope == TransformScope.SKIN_SLOTS:
            return self._skin_slot_candidates

        if scope == TransformScope.WHEEL_FRAMES:
            return self._wheel_frame_candidates

        return self._kart_slot_candidates

    def _compute_edits(self) -> list[BulkColorEdit]:
        """Apply every enabled section's transform as a pipeline on each candidate."""
        enabled_params = [
            section.current_params()
            for section in self._ordered_sections()
            if section.is_enabled()
        ]

        if not enabled_params:
            return []

        edits: list[BulkColorEdit] = []
        for cand in self._current_candidates():
            new_color = cand.current_color
            for params in enabled_params:
                new_color = self._transformer.transform(new_color, params)

            if new_color.value != cand.current_color.value:
                edits.append(BulkColorEdit(
                    asset=cand.asset,
                    slot=cand.slot,
                    color_index=cand.color_index,
                    old_color=cand.current_color,
                    new_color=new_color,
                ))

        return edits

    def _ordered_sections(self) -> list["_OperationSection"]:
        return [self._sections[mode] for mode in _PIPELINE]

    def _refresh_summary(self, edits: list[BulkColorEdit] | None = None) -> None:
        if edits is None:
            edits = self._compute_edits()

        total = len(self._current_candidates())
        if not edits:
            self._summary_label.setText(
                f"No changes (0 of {total} colors match)",
            )
            self._commit_button.setEnabled(False)
        else:
            self._summary_label.setText(
                f"{len(edits)} of {total} colors will change",
            )
            self._commit_button.setEnabled(True)


class _OperationSection(QGroupBox):
    """One collapsible op section in the panel."""

    params_changed = Signal()

    def __init__(
        self,
        mode: TransformMode,
        label: str,
        color_converter: ColorConverter,
        color_picker: PsxColorPicker,
    ) -> None:
        super().__init__(label)
        self._mode = mode
        self._converter = color_converter
        self._picker = color_picker
        self.setCheckable(True)
        self.setChecked(False)
        self.toggled.connect(self.params_changed)

        layout = QFormLayout(self)

        if mode == TransformMode.REPLACE_MATCHES:
            self._build_replace(layout)
        elif mode == TransformMode.REPLACE_HUE:
            self._build_replace_hue(layout)
        elif mode == TransformMode.SHIFT_HUE:
            self._build_hue(layout)
        elif mode == TransformMode.SHIFT_SATURATION:
            self._build_saturation(layout)
        elif mode == TransformMode.SHIFT_BRIGHTNESS:
            self._build_brightness(layout)
        elif mode == TransformMode.RGB_DELTA:
            self._build_rgb_delta(layout)
        elif mode == TransformMode.INVERT:
            self._build_invert(layout)

    @staticmethod
    def scroll_area(sections: list["_OperationSection"]) -> QScrollArea:
        """The sections stacked in a scroll area, so the dialog's buttons stay
        on screen however tall the stack gets."""
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        for section in sections:
            column.addWidget(section)

        column.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll

    def is_enabled(self) -> bool:
        return self.isChecked()

    def current_params(self) -> TransformParams:
        if self._mode == TransformMode.REPLACE_MATCHES:
            return TransformParams(
                mode=self._mode,
                match_color=self._replace_match,
                replace_with=self._replace_target,
            )

        if self._mode == TransformMode.REPLACE_HUE:
            return TransformParams(
                mode=self._mode,
                source_color=self._hue_source,
                target_color=self._hue_target,
                hue_tolerance_degrees=float(self._hue_tolerance_slider.value()),
            )

        if self._mode == TransformMode.SHIFT_HUE:
            return TransformParams(
                mode=self._mode,
                hue_shift_degrees=float(self._hue_slider.value()),
            )

        if self._mode == TransformMode.SHIFT_SATURATION:
            return TransformParams(
                mode=self._mode,
                saturation_shift=self._saturation_slider.value() / 100.0,
            )

        if self._mode == TransformMode.SHIFT_BRIGHTNESS:
            return TransformParams(
                mode=self._mode,
                brightness_shift=self._brightness_slider.value() / 100.0,
            )

        if self._mode == TransformMode.RGB_DELTA:
            return TransformParams(
                mode=self._mode,
                rgb_shift_r=self._rgb_r_slider.value() / 100.0,
                rgb_shift_g=self._rgb_g_slider.value() / 100.0,
                rgb_shift_b=self._rgb_b_slider.value() / 100.0,
            )

        # INVERT and any future parameter-less ops fall through.
        return TransformParams(mode=self._mode)

    def reset_values(self) -> None:
        """Zero out slider values + leave the enable checkbox alone."""
        if self._mode == TransformMode.SHIFT_HUE:
            self._hue_slider.setValue(0)
        elif self._mode == TransformMode.SHIFT_SATURATION:
            self._saturation_slider.setValue(0)
        elif self._mode == TransformMode.SHIFT_BRIGHTNESS:
            self._brightness_slider.setValue(0)
        elif self._mode == TransformMode.RGB_DELTA:
            self._rgb_r_slider.setValue(0)
            self._rgb_g_slider.setValue(0)
            self._rgb_b_slider.setValue(0)
        elif self._mode == TransformMode.INVERT:
            self.setChecked(False)

    def _build_replace(self, layout: QFormLayout) -> None:
        self._replace_match = PsxColor(value=PSX_TRANSPARENT_VALUE)
        self._replace_target = PsxColor(value=PSX_TRANSPARENT_VALUE)

        self._match_button = PsxColorButton(self._converter, self._picker, self._replace_match)
        self._match_button.color_picked.connect(self._on_match_picked)
        layout.addRow("Match:", self._with_sampler(self._match_button))

        self._target_button = PsxColorButton(self._converter, self._picker, self._replace_target)
        self._target_button.color_picked.connect(self._on_target_picked)
        layout.addRow("Replace with:", self._with_sampler(self._target_button))

        hint = QLabel(
            "Every color with the same RGB as Match is replaced with Replace. "
            "Semi-transparency is ignored when matching, and each replaced "
            "color keeps its own. To pick Match off the 3D view, turn "
            "View → Shading off first, or pick it from the slot editor."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888;")
        layout.addRow(hint)

    def _on_match_picked(self, color: PsxColor) -> None:
        self._replace_match = color
        self.params_changed.emit()

    def _on_target_picked(self, color: PsxColor) -> None:
        self._replace_target = color
        self.params_changed.emit()

    def _build_replace_hue(self, layout: QFormLayout) -> None:
        self._hue_source = PsxColor(value=PSX_TRANSPARENT_VALUE)
        self._hue_target = PsxColor(value=PSX_TRANSPARENT_VALUE)

        self._hue_source_button = PsxColorButton(self._converter, self._picker, self._hue_source)
        self._hue_source_button.color_picked.connect(self._on_hue_source_picked)
        layout.addRow("From hue:", self._with_sampler(self._hue_source_button))

        self._hue_target_button = PsxColorButton(self._converter, self._picker, self._hue_target)
        self._hue_target_button.color_picked.connect(self._on_hue_target_picked)
        layout.addRow("To hue:", self._with_sampler(self._hue_target_button))

        self._hue_tolerance_slider, self._hue_tolerance_value = self._slider(
            0, 180, "°",
        )
        self._hue_tolerance_slider.setValue(30)
        layout.addRow(
            "Tolerance:",
            self._wrap(self._hue_tolerance_slider, self._hue_tolerance_value),
        )

        hint = QLabel(
            "Rotates hues within ± Tolerance of the From hue by (To − From). "
            "Saturation and brightness are preserved, so gradients keep their "
            "shading. Near-gray pixels are skipped (no reliable hue)."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888;")
        layout.addRow(hint)

    def _on_hue_source_picked(self, color: PsxColor) -> None:
        self._hue_source = color
        self.params_changed.emit()

    def _on_hue_target_picked(self, color: PsxColor) -> None:
        self._hue_target = color
        self.params_changed.emit()

    def _build_hue(self, layout: QFormLayout) -> None:
        self._hue_slider, self._hue_value = self._slider(-180, 180, "°")
        layout.addRow("Shift:", self._wrap(self._hue_slider, self._hue_value))

    def _build_saturation(self, layout: QFormLayout) -> None:
        self._saturation_slider, self._saturation_value = self._slider(
            -100, 100, "%",
        )
        layout.addRow(
            "Shift:", self._wrap(self._saturation_slider, self._saturation_value),
        )

    def _build_brightness(self, layout: QFormLayout) -> None:
        self._brightness_slider, self._brightness_value = self._slider(
            -100, 100, "%",
        )
        layout.addRow(
            "Shift:", self._wrap(self._brightness_slider, self._brightness_value),
        )
        layout.addRow(self._proportional_hint())

    def _build_rgb_delta(self, layout: QFormLayout) -> None:
        self._rgb_r_slider, self._rgb_r_value = self._slider(-100, 100, "%")
        self._rgb_g_slider, self._rgb_g_value = self._slider(-100, 100, "%")
        self._rgb_b_slider, self._rgb_b_value = self._slider(-100, 100, "%")
        layout.addRow("Red:", self._wrap(self._rgb_r_slider, self._rgb_r_value))
        layout.addRow("Green:", self._wrap(self._rgb_g_slider, self._rgb_g_value))
        layout.addRow("Blue:", self._wrap(self._rgb_b_slider, self._rgb_b_value))
        layout.addRow(self._proportional_hint())

    def _proportional_hint(self) -> QLabel:
        hint = QLabel(
            "Relative to each value: −50% halves it (255 → 128, 40 → 20), "
            "+50% takes it halfway to full. Darkening stops at 8, below which "
            "a color would turn transparent."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888;")
        return hint

    def _build_invert(self, layout: QFormLayout) -> None:
        hint = QLabel(
            "Inverts each color's RGB channels (255 − r, 255 − g, 255 − b). "
            "No parameters — toggle the section to apply.",
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888;")
        layout.addRow(hint)

    def _slider(
        self, minimum: int, maximum: int, suffix: str,
    ) -> tuple[QSlider, QLabel]:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(0)
        slider.setTickPosition(QSlider.TickPosition.NoTicks)

        label = QLabel(f"0{suffix}")
        label.setMinimumWidth(52)
        label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )

        slider.valueChanged.connect(lambda v: label.setText(f"{v:+d}{suffix}"))
        slider.valueChanged.connect(self.params_changed)
        return slider, label

    def _with_sampler(self, button: PsxColorButton) -> QWidget:
        sampler = ScreenColorSampler()
        sampler.color_sampled.connect(button.apply_sampled)

        wrap = QWidget()
        layout = QHBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(button)
        layout.addWidget(sampler)
        layout.addStretch(1)
        return wrap

    def _wrap(self, slider: QSlider, label: QLabel) -> QWidget:
        wrap = QWidget()
        layout = QHBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(slider, 1)
        layout.addWidget(label)
        return wrap
