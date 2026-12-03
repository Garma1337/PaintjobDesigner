# coding: utf-8

from PySide6.QtWidgets import (
    QComboBox,
    QWidget,
)

from paintjob_designer.gui.dialog.styled_dialog import StyledDialog
from paintjob_designer.models import CharacterProfile, KartType


class PickCharacterDialog(StyledDialog):
    """Modal character picker for the New Paintjob / New Skin flow."""

    def __init__(
        self,
        characters: list[CharacterProfile],
        title: str = "Select base character",
        kart_type_filter: KartType | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, title)
        self.setMinimumWidth(360)

        self.add_header(
            title,
            "Pick the character whose VRAM the new asset is seeded from. "
            "This becomes the asset's base — Reset reverts edits to this "
            "character's CLUTs.",
        )

        form = self.form()
        self._combo = QComboBox()
        for character in characters:
            if (
                kart_type_filter is not None
                and character.kart_type != kart_type_filter
            ):
                continue

            self._combo.addItem(
                character.display_name or character.id, character.id,
            )

        form.addRow("Character:", self._combo)
        self._body.addLayout(form)
        self._body.addStretch(1)

        ok_button = self.add_footer("✔️  OK")

        # No characters made it through the filter — disable Ok so the
        # user can't accept an empty selection.
        if self._combo.count() == 0:
            ok_button.setEnabled(False)

    def selected_character_id(self) -> str | None:
        if self._combo.count() == 0:
            return None

        return self._combo.currentData()
