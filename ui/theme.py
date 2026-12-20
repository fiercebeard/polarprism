"""The one place every widget reads its current look from."""

from __future__ import annotations

from ui.palette import GLASS_DAY, GLASS_DUSK, GLASS_NIGHT, LIGHT_DAY, Palette
from ui.tokens import Scale

PALETTES: dict[str, Palette] = {
    "day": GLASS_DAY,
    "dusk": GLASS_DUSK,
    "night": GLASS_NIGHT,
    "light": LIGHT_DAY,
}

PALETTE_ORDER = ("day", "dusk", "night", "light")


class Theme:
    def __init__(self) -> None:
        self._scale = Scale.for_window(800.0, 480.0)
        self.font_scale = 1.0
        self._palette_key = "day"
        self._generation = 0

    @property
    def scale(self) -> Scale:
        return self._scale

    @property
    def palette(self) -> Palette:
        return PALETTES[self._palette_key]

    @property
    def palette_key(self) -> str:
        return self._palette_key

    @property
    def generation(self) -> int:
        """Changes whenever the palette changes, so widgets know to redraw."""
        return self._generation

    def set_palette(self, key: str) -> None:
        if key in PALETTES and key != self._palette_key:
            self._palette_key = key
            self._generation += 1

    def set_scale(self, width: float, height: float) -> None:
        scale = Scale.for_window(width, height, self.font_scale)
        if scale != self._scale:
            self._scale = scale
            self._generation += 1

    def cycle_palette(self) -> str:
        i = PALETTE_ORDER.index(self._palette_key)
        key = PALETTE_ORDER[(i + 1) % len(PALETTE_ORDER)]
        self.set_palette(key)
        return key


THEME = Theme()
