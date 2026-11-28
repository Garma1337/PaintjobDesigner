# coding: utf-8

import colorsys
from dataclasses import dataclass
from enum import Enum

from paintjob_designer.color.converter import ColorConverter
from paintjob_designer.constants import PSX_RGB_MASK, PSX_STP_BIT, RGB_COMPONENT_MAX
from paintjob_designer.models import PsxColor, Rgb888


class TransformMode(Enum):
    """Bulk operations the Transform Colors dialog can apply across a scope."""

    REPLACE_MATCHES = "replace_matches"
    REPLACE_HUE = "replace_hue"
    SHIFT_HUE = "shift_hue"
    SHIFT_BRIGHTNESS = "shift_brightness"
    SHIFT_SATURATION = "shift_saturation"
    RGB_DELTA = "rgb_delta"
    INVERT = "invert"


@dataclass
class TransformParams:
    """Parameters for one invocation of `ColorTransformer.transform`."""

    mode: TransformMode
    match_color: PsxColor | None = None
    replace_with: PsxColor | None = None
    hue_shift_degrees: float = 0.0
    brightness_shift: float = 0.0
    saturation_shift: float = 0.0
    rgb_shift_r: float = 0.0
    rgb_shift_g: float = 0.0
    rgb_shift_b: float = 0.0
    source_color: PsxColor | None = None
    target_color: PsxColor | None = None
    hue_tolerance_degrees: float = 30.0


class ColorTransformer:
    """Applies a `TransformParams` to a single `PsxColor`."""

    _TRANSPARENT_SENTINEL = 0

    # Below this saturation, a color's hue is numerical noise — the RGB→HSV
    # conversion yields essentially arbitrary angles for near-grays. Used to
    # gate REPLACE_HUE so we don't shift whites/grays along with chromatic
    # colors that happen to share their (meaningless) hue.
    _HUE_SATURATION_FLOOR = 0.05

    # The PSX grid keeps the top 5 bits of each channel, so anything below 8
    # becomes 0, and a color whose channels all reach 0 turns transparent.
    # Darkening never takes a channel that started at 8 or more below it.
    _DARKEN_FLOOR = 8

    def __init__(self, color_converter: ColorConverter) -> None:
        self._converter = color_converter

    def transform(self, color: PsxColor, params: TransformParams) -> PsxColor:
        if color.value == self._TRANSPARENT_SENTINEL:
            return color

        if params.mode == TransformMode.REPLACE_MATCHES:
            return self._replace(color, params)

        if params.mode == TransformMode.REPLACE_HUE:
            return self._replace_hue(color, params)

        rgb = self._converter.psx_to_rgb(color)
        r, g, b = rgb.r, rgb.g, rgb.b

        if params.mode == TransformMode.INVERT:
            r = RGB_COMPONENT_MAX - r
            g = RGB_COMPONENT_MAX - g
            b = RGB_COMPONENT_MAX - b
        elif params.mode == TransformMode.RGB_DELTA:
            r = round(self.scale_proportionally(r / RGB_COMPONENT_MAX, params.rgb_shift_r) * RGB_COMPONENT_MAX)
            g = round(self.scale_proportionally(g / RGB_COMPONENT_MAX, params.rgb_shift_g) * RGB_COMPONENT_MAX)
            b = round(self.scale_proportionally(b / RGB_COMPONENT_MAX, params.rgb_shift_b) * RGB_COMPONENT_MAX)
            r, g, b = self._keep_opaque((rgb.r, rgb.g, rgb.b), (r, g, b))
        else:
            h, s, v = colorsys.rgb_to_hsv(
                r / RGB_COMPONENT_MAX,
                g / RGB_COMPONENT_MAX,
                b / RGB_COMPONENT_MAX,
            )

            if params.mode == TransformMode.SHIFT_HUE:
                h = (h + params.hue_shift_degrees / 360.0) % 1.0
            elif params.mode == TransformMode.SHIFT_SATURATION:
                s = self.clamp_unit(s + params.saturation_shift)
            elif params.mode == TransformMode.SHIFT_BRIGHTNESS:
                v = self.scale_proportionally(v, params.brightness_shift)

            r_f, g_f, b_f = colorsys.hsv_to_rgb(h, s, v)
            r = round(r_f * RGB_COMPONENT_MAX)
            g = round(g_f * RGB_COMPONENT_MAX)
            b = round(b_f * RGB_COMPONENT_MAX)

            if params.mode == TransformMode.SHIFT_BRIGHTNESS:
                r, g, b = self._keep_opaque((rgb.r, rgb.g, rgb.b), (r, g, b))

        return self._converter.rgb_to_psx(Rgb888(r=r, g=g, b=b), stp=color.stp)

    def _replace(self, color: PsxColor, params: TransformParams) -> PsxColor:
        """Match on RGB alone and keep the matched color's stp bit, so a
        semi-transparent texel stays semi-transparent. A transparent Match
        matches nothing: transparent texels aren't colors to recolor."""
        match, replace = params.match_color, params.replace_with
        if match is None or replace is None or match.is_transparent:
            return color

        if (color.value & PSX_RGB_MASK) != (match.value & PSX_RGB_MASK):
            return color

        return PsxColor(value=(replace.value & PSX_RGB_MASK) | (color.value & PSX_STP_BIT))

    def _replace_hue(self, color: PsxColor, params: TransformParams) -> PsxColor:
        """Rotate hues inside a tolerance band of `source_color`'s hue."""
        if params.source_color is None or params.target_color is None:
            return color

        src_rgb = self._converter.psx_to_rgb(params.source_color)
        src_h, src_s, _ = colorsys.rgb_to_hsv(
            src_rgb.r / RGB_COMPONENT_MAX,
            src_rgb.g / RGB_COMPONENT_MAX,
            src_rgb.b / RGB_COMPONENT_MAX,
        )

        if src_s < self._HUE_SATURATION_FLOOR:
            # Source is near-gray — no meaningful hue to match against.
            return color

        tgt_rgb = self._converter.psx_to_rgb(params.target_color)
        tgt_h, _, _ = colorsys.rgb_to_hsv(
            tgt_rgb.r / RGB_COMPONENT_MAX,
            tgt_rgb.g / RGB_COMPONENT_MAX,
            tgt_rgb.b / RGB_COMPONENT_MAX,
        )

        rgb = self._converter.psx_to_rgb(color)
        h, s, v = colorsys.rgb_to_hsv(
            rgb.r / RGB_COMPONENT_MAX,
            rgb.g / RGB_COMPONENT_MAX,
            rgb.b / RGB_COMPONENT_MAX,
        )

        if s < self._HUE_SATURATION_FLOOR:
            return color

        tolerance = max(0.0, min(180.0, params.hue_tolerance_degrees)) / 360.0
        if self.hue_distance(h, src_h) > tolerance:
            return color

        delta = tgt_h - src_h
        new_h = (h + delta) % 1.0

        r_f, g_f, b_f = colorsys.hsv_to_rgb(new_h, s, v)

        return self._converter.rgb_to_psx(
            Rgb888(
                r=round(r_f * RGB_COMPONENT_MAX),
                g=round(g_f * RGB_COMPONENT_MAX),
                b=round(b_f * RGB_COMPONENT_MAX),
            ),
            stp=color.stp,
        )

    def _keep_opaque(
        self, before: tuple[int, int, int], after: tuple[int, int, int],
    ) -> tuple[int, int, int]:
        floor = self._DARKEN_FLOOR
        return tuple(
            max(new, floor) if old >= floor else new
            for old, new in zip(before, after)
        )

    @staticmethod
    def scale_proportionally(value: float, shift: float) -> float:
        """Move `value` (0..1) by `shift` (-1..1) relative to where it is.

        Down scales the value itself, so -50% halves both 255 and 40. Up
        scales the room left to the top, so +50% goes halfway to full.
        """
        shift = max(-1.0, min(1.0, shift))
        if shift < 0:
            return value * (1.0 + shift)

        return value + (1.0 - value) * shift

    @staticmethod
    def hue_distance(a: float, b: float) -> float:
        """Shortest angular distance between two hues in [0, 1) space, in [0, 0.5]."""
        d = abs(a - b) % 1.0
        return min(d, 1.0 - d)

    @staticmethod
    def clamp_unit(v: float) -> float:
        return max(0.0, min(1.0, v))
