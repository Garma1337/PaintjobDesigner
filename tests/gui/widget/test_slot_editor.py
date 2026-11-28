# coding: utf-8

import pytest
from PySide6.QtGui import QColor

from paintjob_designer.color.converter import ColorConverter
from paintjob_designer.gui.widget.slot_editor import SlotEditor
from paintjob_designer.models import PsxColor
from paintjob_designer.texture.four_bpp_codec import FourBppCodec


@pytest.fixture
def editor(qapp):
    widget = SlotEditor(ColorConverter(), FourBppCodec())
    widget.set_slots(["front", "icon"])
    yield widget
    widget.deleteLater()


def _pixel(editor: SlotEditor, x: int, y: int) -> QColor:
    image = editor.preview_pixmap("icon").toImage()
    scale = SlotEditor.PREVIEW_SCALE
    return image.pixelColor(x * scale, y * scale)


class TestSlotPreview:

    def test_slots_have_no_preview_by_default(self, editor):
        assert editor.preview_pixmap("front") is None

    def test_preview_draws_the_pixels_with_the_slot_colors(self, editor):
        # 2x1 image: index 1, then index 0 (transparent).
        editor.set_slot_colors("icon", [PsxColor()] + [PsxColor(value=0x001F)] * 15)
        editor.set_slot_preview("icon", bytes([0x01]), 2, 1)

        pixmap = editor.preview_pixmap("icon")
        assert (pixmap.width(), pixmap.height()) == (2 * SlotEditor.PREVIEW_SCALE, SlotEditor.PREVIEW_SCALE)
        assert _pixel(editor, 0, 0).red() == 255
        assert _pixel(editor, 1, 0).alpha() == 0

    def test_color_edits_redraw_the_preview(self, editor):
        editor.set_slot_colors("icon", [PsxColor()] + [PsxColor(value=0x001F)] * 15)
        editor.set_slot_preview("icon", bytes([0x01]), 2, 1)

        editor.update_color("icon", 1, PsxColor(value=0x03E0))

        assert _pixel(editor, 0, 0).green() == 255
        assert _pixel(editor, 0, 0).red() == 0

    def test_reloading_slots_drops_the_preview(self, editor):
        editor.set_slot_preview("icon", bytes([0x01]), 2, 1)

        editor.set_slots(["front", "icon"])

        assert editor.preview_pixmap("icon") is None
