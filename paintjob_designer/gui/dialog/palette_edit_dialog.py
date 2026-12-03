# coding: utf-8

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from paintjob_designer.color.converter import ColorConverter
from paintjob_designer.constants import CLUT_PALETTE_SIZE
from paintjob_designer.gui.dialog.styled_dialog import StyledDialog
from paintjob_designer.gui.util.screen_fit import ScreenFit
from paintjob_designer.gui.widget.color_picker import PsxColorPicker
from paintjob_designer.gui.widget.psx_color_button import PsxColorButton
from paintjob_designer.models import Palette, PsxColor

_MAX_COLORS = CLUT_PALETTE_SIZE
_COLOR_INDEX = "colorIndex"


class PaletteEditDialog(StyledDialog):
    """Name + ordered color list editor for one `Palette`."""

    def __init__(
        self,
        palette: Palette,
        color_converter: ColorConverter,
        color_picker: PsxColorPicker,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, "Edit palette")
        self._converter = color_converter
        self._picker = color_picker

        self._name_edit = QLineEdit(palette.name)
        self._name_edit.setPlaceholderText("e.g. Sunset — warm oranges")
        self._colors: list[PsxColor] = [
            PsxColor(value=c.value) for c in palette.colors
        ]

        self.add_header("Edit palette")

        form = self.form()
        form.addRow("Name:", self._name_edit)
        self._body.addLayout(form)
        self._body.addWidget(self.section_title("Colors"))

        self._body.addWidget(self.hint(
            f"Their order is the slot mapping on apply. At most {_MAX_COLORS}.",
        ))

        self._colors_container = QWidget()
        self._colors_layout = QVBoxLayout(self._colors_container)
        self._colors_layout.setContentsMargins(8, 8, 8, 8)
        self._colors_layout.setSpacing(4)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._colors_container)
        scroll.setMinimumHeight(180)
        self._body.addWidget(scroll, 1)

        add_row = QHBoxLayout()
        self._add_button = self.action_button("➕  Add color", self._on_add_clicked)
        add_row.addWidget(self._add_button)
        add_row.addStretch()
        self._body.addLayout(add_row)

        self.add_footer("💾  Save", self._on_accept)

        self._rebuild_color_rows()
        ScreenFit.resize(self, 480, 540)

    def resulting_palette(self) -> Palette:
        return Palette(
            name=self._name_edit.text().strip(),
            colors=[PsxColor(value=c.value) for c in self._colors],
        )

    def _on_accept(self) -> None:
        if not self._colors:
            QMessageBox.warning(
                self, "Palette is empty",
                "Add at least one color — an empty palette has no colors to apply.",
            )

            return

        self.accept()

    def _on_add_clicked(self) -> None:
        if len(self._colors) >= _MAX_COLORS:
            return

        self._colors.append(PsxColor(value=0x7FFF))  # white, stp=0
        self._rebuild_color_rows()

    def _rebuild_color_rows(self) -> None:
        # Clear existing rows
        while self._colors_layout.count():
            child = self._colors_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()

        for i, color in enumerate(self._colors):
            self._colors_layout.addWidget(self._build_color_row(i, color))

        self._colors_layout.addStretch()
        self._add_button.setEnabled(len(self._colors) < _MAX_COLORS)

    def _build_color_row(self, index: int, color: PsxColor) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        index_label = QLabel(f"[{index:02d}]")
        index_label.setMinimumWidth(36)
        layout.addWidget(index_label)

        button = PsxColorButton(self._converter, self._picker, color, parent=row)
        button.setProperty(_COLOR_INDEX, index)
        button.color_picked.connect(self._on_color_picked)
        layout.addWidget(button)

        up = QPushButton("▲")
        up.setFixedWidth(28)
        up.setProperty("iconOnly", True)
        up.setEnabled(index > 0)
        up.setProperty(_COLOR_INDEX, index)
        up.clicked.connect(self._on_move_up)
        layout.addWidget(up)

        down = QPushButton("▼")
        down.setFixedWidth(28)
        down.setProperty("iconOnly", True)
        down.setEnabled(index < len(self._colors) - 1)
        down.setProperty(_COLOR_INDEX, index)
        down.clicked.connect(self._on_move_down)
        layout.addWidget(down)

        remove = QPushButton("✕")
        remove.setFixedWidth(28)
        remove.setProperty("iconOnly", True)
        remove.setToolTip("Remove this color")
        remove.setProperty(_COLOR_INDEX, index)
        remove.clicked.connect(self._on_remove)
        layout.addWidget(remove)

        layout.addStretch()
        return row

    def _on_color_picked(self, color: PsxColor) -> None:
        index = self.sender().property(_COLOR_INDEX)
        if 0 <= index < len(self._colors):
            self._colors[index] = color

    def _on_move_up(self) -> None:
        index = self.sender().property(_COLOR_INDEX)
        if index <= 0 or index >= len(self._colors):
            return

        self._colors[index - 1], self._colors[index] = (
            self._colors[index], self._colors[index - 1],
        )
        self._rebuild_color_rows()

    def _on_move_down(self) -> None:
        index = self.sender().property(_COLOR_INDEX)
        if index < 0 or index >= len(self._colors) - 1:
            return

        self._colors[index], self._colors[index + 1] = (
            self._colors[index + 1], self._colors[index],
        )
        self._rebuild_color_rows()

    def _on_remove(self) -> None:
        index = self.sender().property(_COLOR_INDEX)
        if 0 <= index < len(self._colors):
            self._colors.pop(index)
            self._rebuild_color_rows()
