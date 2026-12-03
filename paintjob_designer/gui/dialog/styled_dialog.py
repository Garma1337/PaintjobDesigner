# coding: utf-8

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class StyledDialog(QDialog):
    """Shared frame for the app's dialogs: a title and subtitle up top, the
    content in the middle, and a footer whose main action stands out."""

    _MARGIN = 20
    _SECTION_SPACING = 14
    _HEADER_SPACING = 4
    _FORM_COLUMN_SPACING = 16
    _FORM_ROW_SPACING = 10

    def __init__(self, parent: QWidget | None, window_title: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(window_title)
        self._body = QVBoxLayout(self)
        self._body.setContentsMargins(*(self._MARGIN,) * 4)
        self._body.setSpacing(self._SECTION_SPACING)

    def add_header(self, title: str, subtitle: str = "") -> QLabel:
        """Title in bold above a muted subtitle. Returns the subtitle label,
        for a dialog whose description changes."""
        header = QVBoxLayout()
        header.setSpacing(self._HEADER_SPACING)

        title_label = QLabel(title)
        title_label.setObjectName("dialogTitle")
        title_label.setWordWrap(True)
        header.addWidget(title_label)

        subtitle_label = self.hint(subtitle)
        subtitle_label.setVisible(bool(subtitle))
        header.addWidget(subtitle_label)

        self._body.addLayout(header)
        return subtitle_label

    def hint(self, text: str = "") -> QLabel:
        """Secondary text: explanations, units, what a value means."""
        label = QLabel(text, self)
        label.setObjectName("dialogHint")
        label.setWordWrap(True)
        return label

    def section_title(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("dialogSection")
        return label

    def form(self) -> QFormLayout:
        form = QFormLayout()
        form.setHorizontalSpacing(self._FORM_COLUMN_SPACING)
        form.setVerticalSpacing(self._FORM_ROW_SPACING)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        return form

    def add_footer(self, primary_text: str, on_accept: Callable[[], None] | None = None) -> QPushButton:
        """The main action and Cancel. `on_accept` replaces the plain accept,
        for a dialog that validates first. Returns the main button."""
        box = QDialogButtonBox()
        primary = box.addButton(primary_text, QDialogButtonBox.ButtonRole.AcceptRole)
        primary.setProperty("primary", True)
        primary.setDefault(True)
        box.addButton("✖️  Cancel", QDialogButtonBox.ButtonRole.RejectRole)

        box.accepted.connect(on_accept or self.accept)
        box.rejected.connect(self.reject)
        self._body.addWidget(box)
        return primary

    def add_apply_footer(self, on_apply: Callable[[], None]) -> QPushButton:
        """Apply and Close, for a panel that stays open. Returns the Apply button."""
        box = QDialogButtonBox()
        apply_button = box.addButton("✔️  Apply", QDialogButtonBox.ButtonRole.ApplyRole)
        apply_button.setProperty("primary", True)
        apply_button.clicked.connect(on_apply)
        box.addButton("✖️  Close", QDialogButtonBox.ButtonRole.RejectRole)

        box.rejected.connect(self.hide)
        self._body.addWidget(box)
        return apply_button

    def action_button(self, text: str, on_click: Callable[[], None]) -> QPushButton:
        """A secondary button that never becomes the Enter-key default."""
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(on_click)
        return button
