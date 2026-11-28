[<- Back](../README.md)

# Skin Library Format

This document describes the on-disk format the designer writes when you "Export Skin Library As…". A *skin* is a character-bound recolor: it edits the CLUTs and gouraud vertex colors of the character itself (the driver body, the face, character-specific accessories) and is locked to a single character.

For the parallel paintjob-library format (kart-only, with CLUT slots that are character-portable), see [paintjob_library_format.md](paintjob_library_format.md).

**Machine-readable schema**: [`schema/skins_library_schema.json`](../../schema/skins_library_schema.json). Generated from the pydantic models in `paintjob_designer/models/` and kept in lockstep with them via `tests/skin/test_schema.py`. Consumer tools in other languages can validate against this file using any JSON Schema library; the fields / types / examples it emits are authoritative. If the schema and this human-readable doc ever disagree, the schema wins.

## Directory layout

A saved library is a directory of JSON files, one per skin:

```
MySkinLibrary/
├── 00_warpaint_crash.json
├── 01_evil_cortex.json
├── 02_rainbow_pura.json
├── …
```

- Files are named `NN_<slug>.json` where `NN` is the zero-padded library index and `<slug>` is a filesystem-safe derivation of the skin name (falls back to `character_id`, then `skin_NN`).
- Load order is lexicographic on filename, so the `NN_` prefix deterministically round-trips the library's ordering across save/load cycles.
- Skin index has no in-game significance the way a paintjob index does — skins are character-bound, not table-bound. The prefix exists only for stable filename ordering.

## One skin file

Each `.json` is a single `Skin`:

```json
{
  "schema_version": 1,
  "name": "Warpaint Crash",
  "author": "Garma",
  "character_id": "crash",
  "slots": {
    "face": {
      "colors": ["#0000", "#7fff", "#03eb", "..."],
      "pixels": []
    }
  },
  "vertex_overrides": {
    "5":  {"r": 200, "g": 30,  "b": 30},
    "12": {"r": 220, "g": 220, "b": 100}
  }
}
```

### Top-level fields

| Field              | Type   | Meaning                                                                                                                                                                          |
|--------------------|--------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `schema_version`   | int    | Always `1` currently. Consumers should reject newer versions they don't understand.                                                                                              |
| `name`             | string | Artist-supplied display name. May be empty.                                                                                                                                      |
| `author`           | string | Artist-supplied author tag. May be empty.                                                                                                                                        |
| `character_id`     | string | **Required.** The character this skin is bound to. Skin slot names key into that character's specific VRAM rects, so reusing a skin on a different character would miss/corrupt. |
| `slots`            | object | Map of skin-slot name → slot payload. Same shape as paintjob slots (16 PSX colors + optional 4bpp pixels). Slot names are the character's derived skin slots (see below).        |
| `vertex_overrides` | object | Map of gouraud-table index (string-encoded int) → RGB triple. Empty if the skin doesn't override any vertex colors.                                                              |

Skins are **character-bound and not portable**. The designer enforces this by:

- Requiring a `character_id` at creation time (the New Skin flow opens a character picker).
- Only seeding the character's `skin_slots` (never `kart_slots`) into a fresh skin.
- Locking the preview character combo to the bound character whenever a skin is selected.

If a saved skin's `character_id` doesn't exist in the profile, the designer keeps the file in the library but won't render it. Consumers targeting a different mod should check `character_id` against their roster before applying.

### Slot payload

Identical shape to the paintjob format — see [paintjob_library_format.md#slot-payload](paintjob_library_format.md#slot-payload). The only difference is that skin slots key into the character's *skin*-side CLUTs (face, accessories, character-specific detail textures) rather than the kart-side ones.

### Vertex overrides

Standard CTR character bodies are colored per-vertex (Gouraud) rather than via VRAM CLUTs. The mesh's `gouraud_colors` table holds one RGB triple per gouraud entry; geometry references the table by index. To recolor those surfaces you override entries in this table:

| Field   | Type    | Meaning                                                                                                          |
|---------|---------|------------------------------------------------------------------------------------------------------------------|
| key     | string  | Stringified non-negative integer — the gouraud-table index this override replaces.                               |
| `r`     | int     | Red channel, 0–255 (8-bit). Vertex colors aren't quantized through a CLUT, so the full 8-bit precision is kept.  |
| `g`     | int     | Green channel, 0–255.                                                                                            |
| `b`     | int     | Blue channel, 0–255.                                                                                             |

- Indices not present in `vertex_overrides` keep the mesh's baked color.
- The override's int key is JSON-encoded as a string (pydantic auto-coerces back).
- Consumers applying a skin must look up the active character's mesh, iterate the gouraud table, and substitute overridden indices before submitting vertex colors to the GPU.

## Color format

Skin slot colors use the same PSX 16-bit `#xxxx` format as paintjob slots — see [paintjob_library_format.md#color-format](paintjob_library_format.md#color-format).

Vertex override colors use plain 8-bit RGB (`r`, `g`, `b` ∈ 0–255) because gouraud colors aren't routed through a CLUT.

## Canonical slot names

Skin slot names are character-specific. The designer derives them from each character's mesh when the ISO loads: every CLUT the mesh samples that isn't one of the character's kart slots (`config/profile.json`) becomes a skin slot named `extra_<vram_x>_<vram_y>` (e.g. `extra_112_253` is a CLUT at VRAM (112, 253)). This applies to Oxide too.

Consumer tools should treat the slot-name set as authoritative per character; don't hard-code names that aren't in the canonical kart-slot list.

The one exception is the reserved slot `icon`, described next.

## Face icon

The slot named `icon` is the character's face icon (character select, race HUD, results screen), not a mesh CLUT. The designer seeds it into every new skin, so consumers will see it on most skins; skins saved by older versions don't have it, and then the retail icon applies. The slot was added without changing `schema_version`: it has the same shape as every other slot.

- `colors` — the 16 colors of the icon's own CLUT. No other icon or mesh samples that CLUT.
- `pixels` — empty, or one region replacing the whole icon: `width` 44, `height` 26, 4bpp like every other slot. `vram_x` / `vram_y` give where the retail icon sits in `shared.vrm`, in 16-bit VRAM columns.

| Character   | CLUT (x, y) | Icon rect (vram_x, vram_y) |
|-------------|-------------|----------------------------|
| `crash`     | (16, 251)   | (368, 216)                 |
| `cortex`    | (16, 252)   | (256, 216)                 |
| `tiny`      | (16, 253)   | (267, 216)                 |
| `coco`      | (16, 254)   | (278, 216)                 |
| `ngin`      | (16, 255)   | (289, 216)                 |
| `dingo`     | (32, 248)   | (300, 216)                 |
| `polar`     | (32, 249)   | (920, 144)                 |
| `pura`      | (32, 250)   | (931, 144)                 |
| `roo`       | (32, 251)   | (942, 144)                 |
| `papu`      | (32, 252)   | (896, 192)                 |
| `joe`       | (32, 253)   | (907, 192)                 |
| `pinstripe` | (32, 254)   | (918, 192)                 |
| `tropy`     | (32, 255)   | (929, 192)                 |
| `penta`     | (48, 248)   | (940, 192)                 |
| `fakecrash` | (48, 249)   | (896, 218)                 |
| `oxide`     | (48, 250)   | (907, 218)                 |

Every rect is 11 columns x 26 rows (44x26 4bpp pixels). The values come from the icon table in the retail MPK packs and live in `config/profile.json` as each character's `face_icon`. In game, each character has one face icon that every racer of that character shares, so a consumer showing per-racer skins needs its own copy of the CLUT (and pixels) per racer rather than writing these addresses in place.
