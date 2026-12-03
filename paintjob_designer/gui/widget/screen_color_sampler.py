# coding: utf-8

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication, QImage, QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QScreen
from PySide6.QtWidgets import QToolButton, QWidget

from paintjob_designer.models import Rgb888


class ScreenColorSampler(QToolButton):
    """Click it, then click anywhere on screen to sample that pixel. Esc cancels.

    Each screen is covered by a window showing a screenshot of it, so the click
    lands on this app even over other programs, and the sample is read from the
    screenshot rather than from whatever the overlay itself puts on screen.
    """

    color_sampled = Signal(Rgb888)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("screenColorSampler")
        self.setText("🎯  Pick")
        self.setToolTip("Pick a color from the screen. Esc cancels.")
        self._overlays: list[_ScreenOverlay] = []
        self.clicked.connect(self._start)

    def _start(self) -> None:
        if self._overlays:
            return

        for screen in QGuiApplication.screens():
            overlay = _ScreenOverlay(screen)
            overlay.sampled.connect(self._on_sampled)
            overlay.cancelled.connect(self._finish)
            self._overlays.append(overlay)

        for overlay in self._overlays:
            overlay.show()

        if self._overlays:
            first = self._overlays[0]
            first.raise_()
            first.activateWindow()
            first.setFocus()

    def _on_sampled(self, color: Rgb888) -> None:
        self._finish()
        self.color_sampled.emit(color)

    def _finish(self) -> None:
        overlays, self._overlays = self._overlays, []
        for overlay in overlays:
            overlay.close()
            overlay.deleteLater()


class _ScreenOverlay(QWidget):
    """A frozen screenshot of one screen that reports the pixel clicked."""

    sampled = Signal(Rgb888)
    cancelled = Signal()

    def __init__(self, screen: QScreen) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self._image = screen.grabWindow(0).toImage()
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, event: QPaintEvent) -> None:
        QPainter(self).drawImage(self.rect(), self._image)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            self.cancelled.emit()
            return

        color = self.pixel_at(self._image, event.position().toPoint(), self.width(), self.height())
        if color is None:
            self.cancelled.emit()
            return

        self.sampled.emit(color)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            return

        super().keyPressEvent(event)

    @staticmethod
    def pixel_at(image: QImage, point: QPoint, width: int, height: int) -> Rgb888 | None:
        """The screenshot pixel under `point`, a position in a `width` x `height`
        window. The screenshot can be larger than the window on scaled displays."""
        if image.isNull() or width <= 0 or height <= 0:
            return None

        x = min(image.width() - 1, point.x() * image.width() // width)
        y = min(image.height() - 1, point.y() * image.height() // height)
        pixel = image.pixelColor(max(0, x), max(0, y))
        return Rgb888(r=pixel.red(), g=pixel.green(), b=pixel.blue())
