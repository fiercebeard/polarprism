"""A line plot of one or more values over time, with a legend and a time axis."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from kivy.graphics import Color as SetColor
from kivy.graphics import Rectangle

from ui.draw import dashed, line, panel, text, text_width
from ui.palette import Color
from ui.theme import THEME
from ui.tokens import RADIUS
from ui.widgets.base import Painted


class PlotSeries:
    """One line on a plot: a label, a colour and (time, value) pairs."""

    def __init__(
        self, label: str, color: Color | None, values: Sequence[tuple[float, float]], unit: str = ""
    ) -> None:
        self.label = label
        self.color = color
        self.values = tuple(values)
        self.unit = unit


def nice_step(span: float, min_px: float, px: float) -> float:
    """The smallest step in minutes that keeps labels at least ``min_px`` apart."""
    for step in (0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 15.0, 30.0, 60.0, 120.0):
        if step * 60.0 / span * px >= min_px:
            return step
    return 180.0


class TimePlot(Painted):
    def __init__(self, title: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.title = title
        self.series: list[PlotSeries] = []
        self.window = 600.0
        self.bands: list[tuple[float, float, Color]] = []
        self.mean: float | None = None
        self.mean_label = ""
        self.y_range: tuple[float, float] | None = None

    def state(self) -> tuple:
        return (
            self.title,
            [(s.label, s.color, s.unit, len(s.values)) for s in self.series],
            self.window,
            self.bands,
            self.mean,
            self.y_range,
        )

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 60.0 or h < 40.0:
            return
        pal = THEME.palette
        x0, y0 = self.ax, self.ay
        panel(
            (x0, y0),
            (w, h),
            RADIUS * 0.6,
            pal.panel,
            pal.panel_border,
            1.0,
            pal.shadow,
        )
        pad_l = max(w * 0.09, 40.0)
        pad_r = w * 0.03
        pad_t = h * 0.30
        pad_b = h * 0.18
        left, bottom = x0 + pad_l, y0 + pad_b
        right, top = x0 + w - pad_r, y0 + h - pad_t

        title_size = max(10.0, h * 0.085)
        if self.title:
            text(
                self.title,
                x0 + pad_l * 0.4,
                y0 + h - h * 0.035,
                title_size,
                pal.muted,
                halign="left",
                valign="top",
            )
        legend_size = max(9.0, h * 0.075)
        legend_y = top + (pad_t - title_size) * 0.55
        lx = x0 + pad_l * 0.4
        for s in self.series:
            color = s.color or pal.accent
            panel(
                (lx, legend_y - h * 0.03),
                (h * 0.06, h * 0.06),
                h * 0.02,
                color,
                None,
                0.0,
                None,
            )
            label = f"{s.label} {s.unit}".strip()
            tw = text_width(label, legend_size)
            text(
                label,
                lx + h * 0.10,
                legend_y,
                legend_size,
                pal.muted,
                halign="left",
                valign="middle",
            )
            lx += h * 0.10 + tw + w * 0.03

        values = [v for s in self.series for _, v in s.values]
        if self.y_range is not None:
            lo, hi = self.y_range
        elif values:
            lo, hi = min(values), max(values)
            pad = (hi - lo) * 0.15 or 1.0
            lo, hi = lo - pad, hi + pad
        else:
            lo, hi = 0.0, 1.0
        span = hi - lo or 1.0

        def px(t: float) -> float:
            return float(left + (t + self.window) / self.window * (right - left))

        def py(v: float) -> float:
            return float(bottom + (v - lo) / span * (top - bottom))

        step = nice_step(self.window, 64.0, right - left)
        t = -self.window
        while t <= 1e-6:
            px_t = px(t)
            line([px_t, bottom, px_t, top], 1.0, pal.panel_border)
            label = "now" if abs(t) < 1e-6 else f"{t / 60.0:g}m"
            text(label, px_t, bottom - pad_b * 0.35, max(9.0, h * 0.07), pal.dim, valign="top")
            t += step * 60.0
        unit = self.series[0].unit if self.series else ""
        decimals = 0 if unit in ("\u00b0", "%") else 1
        for frac in (0.0, 0.5, 1.0):
            y = bottom + frac * (top - bottom)
            line([left, y, right, y], 1.0, pal.panel_border)
            value = lo + frac * span
            text(
                f"{value:.{decimals}f}",
                left - pad_l * 0.18,
                y,
                max(9.0, h * 0.07),
                pal.dim,
                halign="right",
                valign="middle",
            )

        for ta, tb, color in self.bands:
            SetColor(*color)
            Rectangle(pos=(px(ta), bottom), size=(max(1.0, px(tb) - px(ta)), top - bottom))
        if self.mean is not None:
            y = py(self.mean)
            if bottom <= y <= top:
                dashed((left, y), (right, y), 1.5, pal.muted, 8.0, 6.0)
                if self.mean_label:
                    text(
                        self.mean_label,
                        right - pad_r * 0.5,
                        y,
                        max(9.0, h * 0.07),
                        pal.muted,
                        halign="right",
                        valign="bottom",
                    )

        for s in self.series:
            color = s.color or pal.accent
            pts: list[float] = []
            for t, v in s.values:
                pts.extend((px(t), py(v)))
            if len(pts) >= 4:
                line(pts, max(1.5, h * 0.012), color)
