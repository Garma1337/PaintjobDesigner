# coding: utf-8

from PySide6.QtWidgets import QWidget


class WidgetState:
    """Sets a property that the stylesheet selects on, and restyles the widget."""

    @staticmethod
    def set(widget: QWidget, name: str, value: object) -> None:
        if widget.property(name) == value:
            return

        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()
