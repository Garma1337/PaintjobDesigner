# coding: utf-8

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QWidget

from paintjob_designer.gui.util.widget_state import WidgetState


class SlotRow(QFrame):
    """QFrame that reports right-click context requests."""

    right_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("slotRow")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit()

        super().mousePressEvent(event)

    def set_focused(self, focused: bool) -> None:
        WidgetState.set(self, "state", "focused" if focused else "")
