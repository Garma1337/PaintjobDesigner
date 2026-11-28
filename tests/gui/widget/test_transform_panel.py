# coding: utf-8

from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtWidgets import QWidget

from paintjob_designer.color.converter import ColorConverter
from paintjob_designer.color.transform import ColorTransformer, TransformMode
from paintjob_designer.gui.util.screen_fit import ScreenFit
from paintjob_designer.gui.widget.color_picker import PsxColorPicker
from paintjob_designer.gui.widget.screen_color_sampler import ScreenColorSampler, _ScreenOverlay
from paintjob_designer.gui.widget.transform_panel import TransformColorsPanel
from paintjob_designer.models import PsxColor, Rgb888


def _panel() -> TransformColorsPanel:
    converter = ColorConverter()
    return TransformColorsPanel(ColorTransformer(converter), converter, PsxColorPicker(converter))


class TestTransformPanelFitsTheScreen:

    def test_sections_scroll_instead_of_stretching_the_panel(self, qapp):
        assert _panel().minimumSizeHint().height() < 300

    def test_a_large_size_is_capped_to_the_screen(self, qapp):
        widget = QWidget()
        available = QGuiApplication.primaryScreen().availableGeometry()

        ScreenFit.resize(widget, 5000, 5000)

        assert widget.width() < available.width()
        assert widget.height() < available.height()


class TestScreenSampling:

    def test_sampled_color_becomes_the_match(self, qapp):
        panel = _panel()
        section = panel._sections[TransformMode.REPLACE_MATCHES]
        sampler = section.findChildren(ScreenColorSampler)[0]

        sampler.color_sampled.emit(Rgb888(r=255, g=0, b=0))

        assert section.current_params().match_color == PsxColor(value=0x001F)
        assert section._match_button.color() == PsxColor(value=0x001F)

    def test_every_replace_color_has_a_sampler(self, qapp):
        panel = _panel()

        for mode in (TransformMode.REPLACE_MATCHES, TransformMode.REPLACE_HUE):
            assert len(panel._sections[mode].findChildren(ScreenColorSampler)) == 2

    def test_samples_the_screenshot_pixel_on_scaled_displays(self, qapp):
        image = QImage(250, 100, QImage.Format.Format_RGB32)
        image.fill(QColor(0, 0, 0))
        image.setPixelColor(125, 50, QColor(10, 20, 30))

        # A 200x80 window over a 250x100 screenshot is 125% display scaling.
        color = _ScreenOverlay.pixel_at(image, QPoint(100, 40), 200, 80)

        assert color == Rgb888(r=10, g=20, b=30)
