# coding: utf-8

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from paintjob_designer.gui.dialog.styled_dialog import StyledDialog
from paintjob_designer.gui.util.dialogs import FilePicker
from paintjob_designer.gui.util.screen_fit import ScreenFit
from paintjob_designer.gui.util.widget_state import WidgetState

_REGION_INDEX = "regionIndex"


class MultiRegionTextureImportDialog(StyledDialog):
    """Per-region PNG picker for multi-region slot texture imports.

    One row per region. The user picks a PNG for each; OK is enabled
    once every row has a path. Returns an ordered list of paths matching
    the region order so the caller can feed them straight into
    `MultiRegionTextureImporter`.
    """

    def __init__(
        self,
        parent: QWidget | None,
        *,
        slot_name: str,
        region_specs: list[tuple[int, int]],
        files: FilePicker,
        default_dir: str | None = None,
    ) -> None:
        title = f"Import textures for {slot_name}"
        super().__init__(parent, title)
        self.setMinimumWidth(420)

        self._files = files
        self._default_dir = default_dir
        self._region_specs = list(region_specs)
        self._paths: list[Path | None] = [None] * len(region_specs)
        self._labels: list[QLabel] = []

        self.add_header(
            title,
            f"'{slot_name}' spans {len(region_specs)} VRAM regions. Pick one "
            "PNG per region — they'll share a single 16-color palette so "
            "colors don't drift at the seams.",
        )

        rows = QWidget()
        form = QFormLayout(rows)
        form.setContentsMargins(0, 0, 0, 0)
        for i, (w, h) in enumerate(region_specs):
            row_widget = QWidget()
            row_layout = QVBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(2)

            chosen_label = self.hint("(no file picked)")
            self._labels.append(chosen_label)

            pick_button = self.action_button("📂  Pick PNG...", self._on_pick)
            pick_button.setProperty(_REGION_INDEX, i)

            row_layout.addWidget(chosen_label)
            row_layout.addWidget(pick_button)

            form.addRow(f"Region {i + 1} ({w}×{h}):", row_widget)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(rows)
        self._body.addWidget(scroll, 1)

        self._import_button = self.add_footer("📥  Import")

        self._refresh_ok_enabled()
        ScreenFit.resize(self, 460, self._body.sizeHint().height())

    def chosen_paths(self) -> list[Path]:
        """Return the user's per-region picks. Caller checks `exec()` first."""
        return [p for p in self._paths if p is not None]

    def _on_pick(self) -> None:
        region_index = self.sender().property(_REGION_INDEX)
        path = self._files.pick_open_path(
            self,
            f"Pick PNG for region {region_index + 1}",
            self._default_dir,
            "PNG images (*.png);;All files (*)",
        )

        if path is None:
            return

        self._paths[region_index] = Path(path)
        self._labels[region_index].setText(Path(path).name)
        WidgetState.set(self._labels[region_index], "picked", True)
        self._refresh_ok_enabled()

    def _refresh_ok_enabled(self) -> None:
        all_picked = all(p is not None for p in self._paths)
        self._import_button.setEnabled(all_picked)
