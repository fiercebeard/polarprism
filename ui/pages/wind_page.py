"""The wind screen: what the wind has been doing, and how the boat has been sailing."""

from __future__ import annotations

from typing import Any

from signalk.derived import Derived
from ui.pages.base import Page
from ui.palette import Color
from ui.theme import THEME
from ui.widgets.backdrop import Backdrop
from ui.widgets.controls import Segmented
from ui.widgets.plot import PlotSeries, TimePlot

WINDOWS_S = (300.0, 900.0, 1800.0, 3600.0)
WINDOWS_LABEL = ("5m", "15m", "30m", "60m")
MAX_POINTS = 360
BAND_TINT = 0.10


def windowed(
    series: tuple[tuple[float, float], ...], now: float, seconds: float
) -> list[tuple[float, float]]:
    start = now - seconds
    return [(t - now, v) for t, v in series if t >= start]


def downsample(
    points: list[tuple[float, float]], limit: int = MAX_POINTS
) -> list[tuple[float, float]]:
    if len(points) <= limit:
        return points
    step = (len(points) - 1) / (limit - 1)
    return [points[min(len(points) - 1, round(i * step))] for i in range(limit)]


def unwrap(values: list[float]) -> list[float]:
    """Fold each value to the turn of the compass closest to the first one, so 350 to 10 is a rise."""
    if not values:
        return []
    out = [values[0]]
    for v in values[1:]:
        delta = (v - out[-1] + 180.0) % 360.0 - 180.0
        out.append(out[-1] + delta)
    return out


def centre(values: list[float]) -> tuple[list[float], float]:
    mean = sum(values) / len(values) if values else 0.0
    return [v - mean for v in values], mean


class WindPage(Page):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.backdrop = Backdrop()
        self.windows = Segmented(options=WINDOWS_LABEL, index=2, on_change=self._set_window)
        self.main = TimePlot(title="True wind direction, degrees from the window mean")
        self.strip = TimePlot(title="True wind speed")
        self.speeds = TimePlot(title="Speeds")
        self.angles = TimePlot(title="Angles")
        self.perf = TimePlot(title="Performance")
        self.directions = TimePlot(title="Bearings")
        for child in (
            self.backdrop,
            self.windows,
            self.main,
            self.strip,
            self.speeds,
            self.angles,
            self.perf,
            self.directions,
        ):
            self.add_widget(child)

    def _set_window(self, index: int) -> None:
        self._queue()

    def relayout(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        gap = max(6.0, 10.0 * self.scale.factor)
        self.backdrop.pos = (0.0, 0.0)
        self.backdrop.size = (w, h)
        seg_w = min(w * 0.34, self.scale.target * 4.4)
        seg_h = max(self.scale.target * 0.72, h * 0.09)
        self.windows.pos = (w - gap - seg_w, h - gap - seg_h)
        self.windows.size = (seg_w, seg_h)
        top = h - gap - seg_h - gap
        strip_h = max(h * 0.14, self.scale.target * 0.9)
        main_h = max(h * 0.20, (top - gap) * 0.42)
        main_y = top - main_h
        panel_y0 = gap + strip_h + gap
        panel_h = (main_y - gap - panel_y0 - gap) / 2
        cell_w = (w - 3 * gap) / 2
        self.strip.pos = (gap, gap)
        self.strip.size = (w - 2 * gap, strip_h)
        self.main.pos = (gap, main_y)
        self.main.size = (w - 2 * gap, main_h)
        for widget, x, y in (
            (self.speeds, gap, panel_y0 + panel_h + gap),
            (self.angles, gap + cell_w + gap, panel_y0 + panel_h + gap),
            (self.perf, gap, panel_y0),
            (self.directions, gap + cell_w + gap, panel_y0),
        ):
            widget.pos = (x, y)
            widget.size = (cell_w, max(30.0, panel_h))

    def refresh(self, data: Derived, dt: float) -> None:
        pal = THEME.palette
        now = data.now
        window = WINDOWS_S[self.windows.index]
        lift = -1.0 if (data.twa or 0.0) >= 0.0 else 1.0

        twd = windowed(data.twd_series, now, window)
        twd_values = [v for _, v in twd]
        unwrapped = unwrap(twd_values)
        centred, mean = centre(unwrapped)
        times = [t for t, _ in twd]
        self.main.window = window
        self.main.series = [
            PlotSeries("TWD", pal.true_wind, list(zip(times, centred, strict=True)), "\u00b0")
        ]
        self.main.mean = None
        self.main.mean_label = f"mean {mean % 360:03.0f}\u00b0" if unwrapped else ""
        self.main.bands = self._bands(times, unwrapped, lift)
        self.main.invalidate()

        tws = windowed(data.tws_series, now, window)
        tws_values = [v for _, v in tws]
        avg = sum(tws_values) / len(tws_values) if tws_values else 0.0
        self.strip.window = window
        self.strip.series = [PlotSeries("TWS", pal.accent, downsample(tws), "kts")]
        self.strip.mean = avg if tws_values else None
        self.strip.mean_label = f"avg {avg:.1f}" if tws_values else ""
        self.strip.invalidate()

        self.speeds.series = [
            PlotSeries(
                "TWS", pal.true_wind, downsample(windowed(data.tws_series, now, window)), "kts"
            ),
            PlotSeries("STW", pal.text, downsample(windowed(data.bsp_series, now, window)), "kts"),
            PlotSeries("SOG", pal.cog, downsample(windowed(data.sog_series, now, window)), "kts"),
        ]
        self.angles.series = [
            PlotSeries(
                "TWA", pal.true_wind, downsample(windowed(data.twa_series, now, window)), "\u00b0"
            ),
            PlotSeries(
                "AWA", pal.app_wind, downsample(windowed(data.awa_series, now, window)), "\u00b0"
            ),
        ]
        self.perf.series = [
            PlotSeries("Polar", pal.good, downsample(windowed(data.perf_series, now, window)), "%"),
        ]
        dir_points = []
        for name, series in (
            ("TWD", data.twd_series),
            ("HDG", data.hdg_series),
            ("COG", data.cog_series),
        ):
            points = windowed(series, now, window)
            values = unwrap([v for _, v in points])
            centred, _ = centre(values)
            dir_points.append(
                PlotSeries(
                    name,
                    {"TWD": pal.true_wind, "HDG": pal.heading, "COG": pal.cog}[name],
                    list(zip([t for t, _ in points], centred, strict=True)),
                    "\u00b0",
                )
            )
        self.directions.series = dir_points
        for widget in (self.speeds, self.angles, self.perf, self.directions):
            widget.window = window
            widget.invalidate()

    def _bands(
        self, times: list[float], unwrapped: list[float], lift: float
    ) -> list[tuple[float, float, Color]]:
        """Tint the stretches where the wind moved towards the boat (lift) or away (header)."""
        if len(times) < 3 or len(unwrapped) < 3:
            return []
        pal = THEME.palette
        tint = {
            True: (pal.good[0], pal.good[1], pal.good[2], BAND_TINT),
            False: (pal.warn[0], pal.warn[1], pal.warn[2], BAND_TINT),
        }
        bands: list[tuple[float, float, Color]] = []
        start = times[0]
        current = None
        for i in range(1, len(unwrapped)):
            is_lift = (unwrapped[i] - unwrapped[0]) * lift > 0.5
            if current is None:
                current = is_lift
            elif is_lift != current:
                bands.append((start, times[i], tint[current]))
                start = times[i]
                current = is_lift
        bands.append((start, times[-1], tint[current if current is not None else True]))
        return bands
