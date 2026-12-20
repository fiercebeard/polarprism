"""The sailing rose: the boat is fixed with its bow up, everything else is drawn relative to it.

Angles relative to the bow are signed: positive is starboard. That matches how
a helmsman sees the wind, and it is why every pointer also carries a letter.
"""

from __future__ import annotations

import math
from typing import Any

from ui.draw import (
    arrow_head,
    bxy,
    circle,
    dashed,
    line,
    panel,
    polygon,
    sector,
    text,
    wrap360,
)
from ui.palette import Color
from ui.theme import THEME
from ui.tokens import LINE, RADIUS
from ui.widgets.base import Painted, glide

STEER = 1
TACTICAL = 2
ALL = 3

CLUTTER_LABELS = {STEER: "Steer", TACTICAL: "Tactical", ALL: "All"}
_ANIMATED = ("heading", "twa", "awa", "cog")


def _tag(label: str, x: float, y: float, size: float, color: Color, back: Color) -> None:
    sector(x, y, 0.0, size * 0.82, 0.0, 360.0, back)
    text(label, x, y, size, color, bold=True)


class Dial(Painted):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.heading: float | None = 0.0
        self.cog: float | None = None
        self.twa: float | None = None
        self.awa: float | None = None
        self.tws: float | None = None
        self.target_twa: float | None = None
        self.shift_range: tuple[float, float] | None = None
        self.waypoint: float | None = None
        self.clutter = TACTICAL
        self._shown: dict[str, float] = {name: 0.0 for name in _ANIMATED}
        self._seen: set[str] = set()

    def snap(self) -> None:
        glide(self._shown, self._seen, self, _ANIMATED, ("heading", "cog"), 1.0e9)
        self.invalidate()

    def tick(self, dt: float) -> None:
        if glide(self._shown, self._seen, self, _ANIMATED, ("heading", "cog"), dt):
            self.invalidate()

    def state(self) -> tuple:
        shown = tuple(round(v, 1) for v in self._shown.values())
        missing = tuple(getattr(self, n) is None for n in _ANIMATED)
        return (shown, missing, self.target_twa, self.shift_range, self.waypoint, self.clutter)

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 24.0 or h < 24.0:
            return
        pal = THEME.palette
        cx, cy = self.center_x, self.center_y
        size = min(w, h)
        r = size * 0.475
        lw = max(1.0, LINE * size / 300.0)
        hdg = self._shown["heading"]

        sector(cx, cy, 0.0, r * 0.985, 0.0, 360.0, pal.panel)
        circle(cx, cy, r, lw * 1.7, pal.panel_border)
        circle(cx, cy, r * 0.795, lw * 0.9, pal.dim)

        for b in range(0, 360, 5):
            rb = b - hdg
            if b % 30 == 0:
                ln, col, weight = 0.075, pal.text, 1.9
            elif b % 15 == 0:
                ln, col, weight = 0.05, pal.muted, 1.3
            else:
                ln, col, weight = 0.03, pal.dim, 1.0
            x0, y0 = bxy(cx, cy, r * 0.965, rb)
            x1, y1 = bxy(cx, cy, r * (0.965 - ln), rb)
            line([x0, y0, x1, y1], lw * weight, col)

        for b in range(0, 360, 30):
            rb = wrap360(b - hdg + 180.0) - 180.0
            if abs(rb) < 26.0:
                continue
            cardinal = b % 90 == 0
            label = "NESW"[b // 90] if cardinal else f"{b:03d}"
            x, y = bxy(cx, cy, r * 0.88, rb)
            text(label, x, y, r * 0.11, pal.text if cardinal else pal.muted, bold=cardinal)

        chip_w, chip_h = r * 0.66, r * 0.215
        panel(
            (cx - chip_w / 2, cy + r * 0.715),
            (chip_w, chip_h),
            RADIUS * 0.35,
            pal.heading,
            None,
            0.0,
            None,
        )
        text(
            f"{round(wrap360(hdg)) % 360:03d}\u00b0",
            cx,
            cy + r * 0.8225,
            r * 0.15,
            pal.bg_top,
            bold=True,
        )
        polygon(
            [(cx - r * 0.055, cy + r * 0.99), (cx + r * 0.055, cy + r * 0.99), (cx, cy + r * 0.92)],
            pal.heading,
        )

        if self.clutter >= TACTICAL and self.shift_range is not None:
            sector(
                cx,
                cy,
                r * 0.80,
                r * 0.945,
                self.shift_range[0] - hdg,
                self.shift_range[1] - hdg,
                pal.shift,
            )

        twa = self._shown["twa"] if self.twa is not None else None
        if twa is not None and self.target_twa is not None and self.clutter >= TACTICAL:
            twd = twa + hdg
            off = 180.0 - abs(self.target_twa)
            for mult, tag in ((-1.0, "S"), (1.0, "P")):
                rb = wrap360(twd + mult * off) - hdg
                tip = bxy(cx, cy, r * 0.965, rb)
                dashed((cx, cy), tip, lw * 1.2, pal.layline)
                tx, ty = bxy(cx, cy, r * 0.72, rb)
                _tag(tag, tx, ty, r * 0.095, pal.true_wind, pal.bg_bottom)

        if self.target_twa is not None and self.clutter >= TACTICAL:
            for t in (abs(self.target_twa), -abs(self.target_twa)):
                pts: list[float] = []
                for k in range(7):
                    a = t - 3.5 + 7.0 * k / 6.0
                    pts.extend(bxy(cx, cy, r * 0.945, a))
                line(pts, lw * 3.2, pal.good)

        if self.cog is not None and self.clutter >= TACTICAL:
            rb = self._shown["cog"]
            dashed(bxy(cx, cy, r * 0.15, rb), bxy(cx, cy, r * 0.46, rb), lw * 1.3, pal.cog)
            tx, ty = bxy(cx, cy, r * 0.55, rb)
            _tag("C", tx, ty, r * 0.085, pal.cog, pal.bg_bottom)

        if self.waypoint is not None and self.clutter >= ALL:
            rb = wrap360(self.waypoint) - hdg
            dashed(bxy(cx, cy, r * 0.30, rb), bxy(cx, cy, r * 0.965, rb), lw * 1.1, pal.waypoint)
            tx, ty = bxy(cx, cy, r * 0.86, rb)
            _tag("W", tx, ty, r * 0.085, pal.waypoint, pal.bg_bottom)

        if self.twa is not None:
            rb = self._shown["twa"]
            a = math.radians(rb)
            px, py = math.cos(a), -math.sin(a)
            start = bxy(cx, cy, r * 0.12, rb)
            end = bxy(cx, cy, r * 0.52, rb)
            line([start[0], start[1], end[0], end[1]], lw * 3.6, pal.true_wind, glow=not pal.night)
            arrow_head(cx, cy, r * 0.60, rb, r * 0.10, pal.true_wind)
            tx, ty = bxy(cx, cy, r * 0.40, rb)
            _tag(
                "T",
                tx + px * r * 0.085,
                ty + py * r * 0.085,
                r * 0.10,
                pal.true_wind,
                pal.bg_bottom,
            )
            if self.tws is not None and self.clutter >= ALL:
                bx, by = bxy(cx, cy, r * 0.40, rb)
                text(
                    f"{self.tws:.1f}",
                    bx - px * r * 0.13,
                    by - py * r * 0.13,
                    r * 0.09,
                    pal.true_wind,
                )

        if self.awa is not None:
            rb = self._shown["awa"]
            start = bxy(cx, cy, r * 0.20, rb)
            end = bxy(cx, cy, r * 0.72, rb)
            line([start[0], start[1], end[0], end[1]], lw * 2.2, pal.app_wind, glow=not pal.night)
            arrow_head(cx, cy, r * 0.79, rb, r * 0.085, pal.app_wind)
            tx, ty = bxy(cx, cy, r * 0.89, rb)
            _tag("A", tx, ty, r * 0.09, pal.app_wind, pal.bg_bottom)

        sector(cx, cy, 0.0, r * 0.085, 0.0, 360.0, pal.bg_bottom)
        polygon(
            [
                (cx, cy + r * 0.17),
                (cx + r * 0.058, cy + r * 0.01),
                (cx + r * 0.044, cy - r * 0.135),
                (cx - r * 0.044, cy - r * 0.135),
                (cx - r * 0.058, cy + r * 0.01),
            ],
            pal.heading,
        )
