"""Numeric tiles: one big number with its label and unit, plus one supporting line."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ui.draw import fit_size, panel, sparkline, text, text_width
from ui.palette import Color
from ui.theme import THEME
from ui.tokens import RADIUS
from ui.widgets.base import Painted


def tone_color(tone: str) -> Color:
    pal = THEME.palette
    return {
        "good": pal.good,
        "warn": pal.warn,
        "alarm": pal.alarm,
        "stale": pal.dim,
        "muted": pal.muted,
    }.get(tone, pal.text)


class DataTile(Painted):
    """The workhorse of the interface: a label, a unit and one large number."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.label = ""
        self.unit = ""
        self.value = "---"
        self.sub = ""
        self.sub_value = ""
        self.sub_tone = "normal"
        self.side: str | None = None
        self.tone = "normal"
        self.trend: Sequence[float] = ()

    def state(self) -> tuple:
        return (
            self.label,
            self.unit,
            self.value,
            self.sub,
            self.sub_value,
            self.sub_tone,
            self.side,
            self.tone,
            tuple(round(v, 4) for v in self.trend),
        )

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 12.0 or h < 12.0:
            return
        pal = THEME.palette
        x, y = self.ax, self.ay
        panel(
            (x, y),
            (w, h),
            RADIUS * 0.6,
            pal.panel,
            pal.panel_border,
            1.0,
            pal.shadow,
        )
        pad = min(w, h) * 0.09
        stale = self.tone == "stale"
        small = max(9.0, min(h * 0.135, w * 0.12))
        unit_w = text_width(self.unit, small) if self.unit else 0.0
        label_size = fit_size(
            self.label.upper(), small, max(10.0, w - 2 * pad - unit_w - small * 0.6)
        )
        text(
            self.label.upper(),
            x + pad,
            y + h - pad,
            label_size,
            pal.dim if stale else pal.muted,
            halign="left",
            valign="top",
        )
        text(self.unit, x + w - pad, y + h - pad, small, pal.dim, halign="right", valign="top")

        value = "---" if stale else self.value
        chip = h * 0.17 * 1.9 if self.side else 0.0
        want = h * 0.50
        size = min(want, fit_size(value, want, w - 2 * pad - chip, bold=True))
        text(value, x + pad, y + h * 0.47, size, tone_color(self.tone), bold=True, halign="left")
        if self.side:
            ch = h * 0.17
            cw = ch * 1.25
            cx = x + w - pad - cw
            cy = y + h * 0.47 - ch / 2
            panel((cx, cy), (cw, ch), ch * 0.35, pal.text, None, 0.0, None)
            text(self.side, cx + cw / 2, cy + ch / 2, ch * 0.92, pal.bg_top, bold=True)

        base = max(9.0, min(h * 0.20, w * 0.085, size * 0.38))
        by = y + pad * 1.2
        used = 0.0
        if self.sub:
            sw, _ = text(self.sub, x + pad, by, base, pal.muted, halign="left")
            used = sw
            if self.sub_value:
                gap = base * 0.4
                vw, _ = text(
                    self.sub_value,
                    x + pad + sw + gap,
                    by,
                    base,
                    tone_color(self.sub_tone),
                    bold=True,
                    halign="left",
                )
                used += gap + vw
        if len(self.trend) >= 2:
            tw = min(w * 0.36, (w - 2 * pad) * 0.45)
            if used + base * 0.8 + tw <= w - 2 * pad or not self.sub:
                color = (
                    tone_color(self.tone) if self.tone in ("good", "warn", "alarm") else pal.accent
                )
                sparkline(x + w - pad - tw, y + pad * 0.9, tw, h * 0.22, self.trend, color)
