# coding: utf-8

from unittest.mock import MagicMock

import pytest

from paintjob_designer.color.converter import ColorConverter
from paintjob_designer.color.gradient import GradientGenerator
from paintjob_designer.color.transform import ColorTransformer
from paintjob_designer.config.store import ConfigStore
from paintjob_designer.gui.dialog.edit_metadata_dialog import EditMetadataDialog
from paintjob_designer.gui.dialog.gradient_fill_dialog import GradientFillDialog
from paintjob_designer.gui.dialog.multi_region_texture_import_dialog import MultiRegionTextureImportDialog
from paintjob_designer.gui.dialog.palette_apply_dialog import PaletteApplyDialog
from paintjob_designer.gui.dialog.palette_edit_dialog import PaletteEditDialog
from paintjob_designer.gui.dialog.pick_character_dialog import PickCharacterDialog
from paintjob_designer.gui.dialog.vertex_transform_dialog import VertexTransformDialog
from paintjob_designer.gui.main_window import MainWindow
from paintjob_designer.gui.widget.color_picker import PsxColorPicker
from paintjob_designer.gui.widget.transform_panel import TransformColorsPanel
from paintjob_designer.models import CharacterProfile, Palette, PsxColor
from paintjob_designer.services import container

# A 1280x720 laptop at 125% scaling leaves about 1024x528 above the taskbar,
# and the title bar takes some of that.
_SMALL_SCREEN_HEIGHT = 480

_CONVERTER = ColorConverter()
_PICKER = PsxColorPicker(_CONVERTER)
_COLORS = [PsxColor(value=0x1234 + i) for i in range(16)]

_DIALOGS = {
    "edit metadata": lambda: EditMetadataDialog(
        None, title="t", name="n", author="a", base_character_options=["Crash"],
    ),
    "gradient fill": lambda: GradientFillDialog(
        "slot", _COLORS, _CONVERTER, GradientGenerator(_CONVERTER), _PICKER,
    ),
    "multi-region import": lambda: MultiRegionTextureImportDialog(
        None, slot_name="slot", region_specs=[(64, 32)] * 12, files=MagicMock(),
    ),
    "palette apply": lambda: PaletteApplyDialog(Palette(name="p", colors=_COLORS), "pj", "slot", _CONVERTER),
    "palette edit": lambda: PaletteEditDialog(Palette(name="p", colors=_COLORS), _CONVERTER, _PICKER),
    "pick character": lambda: PickCharacterDialog(
        [CharacterProfile(id=f"c{i}", display_name=f"Character {i}") for i in range(16)],
    ),
    "vertex transform": lambda: VertexTransformDialog(ColorTransformer(_CONVERTER), _CONVERTER, _PICKER),
    "transform colors": lambda: TransformColorsPanel(ColorTransformer(_CONVERTER), _CONVERTER, _PICKER),
}


class TestDialogsFitSmallScreens:

    @pytest.mark.parametrize("name", list(_DIALOGS))
    def test_dialog_can_shrink_to_a_small_screen(self, qapp, name):
        dialog = _DIALOGS[name]()

        assert dialog.minimumSizeHint().height() <= _SMALL_SCREEN_HEIGHT
        dialog.deleteLater()

    def test_main_window_can_shrink_to_a_small_screen(self, qapp, tmp_path):
        instances = container._instances
        config_factory = container._factories["config_store"]
        container._instances = {}
        container.register("config_store", lambda c: ConfigStore(tmp_path / "config.json"))

        try:
            window = MainWindow(container)
            assert window.minimumSizeHint().height() <= _SMALL_SCREEN_HEIGHT
            window.deleteLater()
        finally:
            container._factories["config_store"] = config_factory
            container._instances = instances
