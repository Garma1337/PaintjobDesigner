# coding: utf-8

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget


class ScreenFit:
    """Keeps a window's starting size inside the screen it opens on."""

    # Room for the title bar and window frame, which the size doesn't include.
    _FRAME_MARGIN = 80

    @staticmethod
    def resize(widget: QWidget, width: int, height: int) -> None:
        anchor = widget.parentWidget() or widget
        screen = anchor.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            widget.resize(width, height)
            return

        available = screen.availableGeometry()
        widget.resize(
            min(width, available.width() - ScreenFit._FRAME_MARGIN),
            min(height, available.height() - ScreenFit._FRAME_MARGIN),
        )
