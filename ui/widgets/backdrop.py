"""The background behind every screen."""

from __future__ import annotations

from ui.draw import gradient
from ui.theme import THEME
from ui.widgets.base import Painted


class Backdrop(Painted):
    def draw(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        pal = THEME.palette
        gradient((self.ax, self.ay), (w, h), pal.bg_top, pal.bg_bottom)
