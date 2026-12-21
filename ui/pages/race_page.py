"""The race screen: a clock, the start line and how the boat sits on it."""

from __future__ import annotations

import math
import time
from typing import Any

from routes.parser import haversine_distance_m, initial_bearing_rad
from signalk.derived import Derived
from ui.format import bearing, num
from ui.pages.base import Page
from ui.widgets.backdrop import Backdrop
from ui.widgets.controls import AdviceStrip, BigButton, Segmented
from ui.widgets.tile import DataTile


def fmt_clock(seconds: float | None) -> str:
    """mm:ss, or h:mm:ss once a race runs past an hour."""
    if seconds is None:
        return "--:--"
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def distance_to_line(
    boat: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
) -> float:
    """Metres from the boat to the segment a-b, or to the nearer end when beyond it."""
    seg = haversine_distance_m(a[0], a[1], b[0], b[1])
    if seg <= 0.0:
        return haversine_distance_m(boat[0], boat[1], a[0], a[1])
    d13 = haversine_distance_m(a[0], a[1], boat[0], boat[1])
    theta13 = initial_bearing_rad(a[0], a[1], boat[0], boat[1])
    theta12 = initial_bearing_rad(a[0], a[1], b[0], b[1])
    along = d13 * math.cos(theta13 - theta12)
    cross = abs(d13 * math.sin(theta13 - theta12))
    if 0.0 <= along <= seg:
        return cross
    return min(
        haversine_distance_m(boat[0], boat[1], a[0], a[1]),
        haversine_distance_m(boat[0], boat[1], b[0], b[1]),
    )


def favoured_end(
    boat: tuple[float, float], a: tuple[float, float], b: tuple[float, float], twd: float
) -> str:
    """The end that lies closer to where the wind comes from."""
    wa = abs(
        (
            (initial_bearing_rad(boat[0], boat[1], a[0], a[1]) - math.radians(twd) + math.pi)
            % (2 * math.pi)
        )
        - math.pi
    )
    wb = abs(
        (
            (initial_bearing_rad(boat[0], boat[1], b[0], b[1]) - math.radians(twd) + math.pi)
            % (2 * math.pi)
        )
        - math.pi
    )
    return "A" if wa <= wb else "B"


def line_bias(a: tuple[float, float], b: tuple[float, float], twd: float) -> float:
    """Degrees between the line and the wind, 0 to 90."""
    line_brg = math.degrees(initial_bearing_rad(a[0], a[1], b[0], b[1]))
    diff = abs((line_brg - twd + 180.0) % 360.0 - 180.0)
    return min(diff, 180.0 - diff)


def fmt_nm(metres: float | None) -> str:
    if metres is None:
        return "---"
    nm = metres / 1852.0
    return f"{nm:.2f}" if nm < 10.0 else f"{nm:.1f}"


class RacePage(Page):
    COUNTDOWN_S = (180.0, 300.0, 600.0)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.backdrop = Backdrop()
        self.timer = DataTile()
        self.timer.label = "Start in"
        self.timer.unit = ""
        self.tiles = {key: DataTile() for key in ("bsp", "twa", "tws", "hdg")}
        for key, (label, unit) in {
            "bsp": ("Boat speed", "kts"),
            "twa": ("Wind angle", "\u00b0"),
            "tws": ("True wind", "kts"),
            "hdg": ("Heading", "\u00b0"),
        }.items():
            self.tiles[key].label = label
            self.tiles[key].unit = unit
        self.length = Segmented(options=("3m", "5m", "10m"), index=1, on_change=self._noop)
        self.start_button = BigButton("Start", on_release=self.start)
        self.mark_a = BigButton("Mark A", on_release=self._mark_a)
        self.mark_b = BigButton("Mark B", on_release=self._mark_b)
        self.clear = BigButton("Clear line", on_release=self.clear_line)
        self.mob_button = BigButton("MOB", on_release=self._toggle_mob)
        self.strip = AdviceStrip()
        for child in (
            self.backdrop,
            self.timer,
            *self.tiles.values(),
            self.length,
            self.start_button,
            self.mark_a,
            self.mark_b,
            self.mob_button,
            self.clear,
            self.strip,
        ):
            self.add_widget(child)
        self._start_ts: float | None = None
        self._a: tuple[float, float] | None = None
        self._b: tuple[float, float] | None = None
        self._boat: tuple[float, float] | None = None

    def _noop(self, index: int) -> None:
        return None

    def start(self) -> None:
        self._start_ts = time.time() + self.COUNTDOWN_S[self.length.index]

    def _mark_a(self) -> None:
        if self._boat is not None:
            self._a = self._boat

    def _mark_b(self) -> None:
        if self._boat is not None:
            self._b = self._boat

    def clear_line(self) -> None:
        self._start_ts = None
        self._a = None
        self._b = None

    def _toggle_mob(self) -> None:
        if self._boat is not None and self.state.mob is None:
            self.state.mob = self._boat
        else:
            self.state.mob = None

    def relayout(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        gap = max(6.0, 10.0 * self.scale.factor)
        self.backdrop.pos = (0.0, 0.0)
        self.backdrop.size = (w, h)
        seg_h = max(self.scale.target * 0.72, h * 0.09)
        btn_w = self.scale.target * 1.5
        row1_y = h - gap - seg_h
        x = gap
        for button in (self.mark_a, self.mark_b, self.mob_button, self.clear):
            button.pos = (x, row1_y)
            button.size = (btn_w, seg_h)
            x += btn_w + gap
        self.length.pos = (w - gap - min(w * 0.30, self.scale.target * 3.6), row1_y)
        self.length.size = (min(w * 0.30, self.scale.target * 3.6), seg_h)
        strip_h = max(self.scale.target, h * 0.11)
        self.strip.pos = (gap, gap)
        self.strip.size = (w - 2 * gap, strip_h)
        mid_bottom = gap + strip_h + gap
        mid_top = row1_y - gap
        mid_h = max(mid_top - mid_bottom, 40.0)
        timer_w = w * 0.52
        self.timer.pos = (gap, mid_bottom)
        self.timer.size = (timer_w, mid_h)
        cell_w = (w - timer_w - 4 * gap) / 2
        cell_h = (mid_h - gap) / 2
        for i, key in enumerate(("bsp", "twa")):
            self.tiles[key].pos = (
                gap + timer_w + gap + (i % 2) * (cell_w + gap),
                mid_bottom + cell_h + gap,
            )
            self.tiles[key].size = (cell_w, cell_h)
        for i, key in enumerate(("tws", "hdg")):
            self.tiles[key].pos = (gap + timer_w + gap + (i % 2) * (cell_w + gap), mid_bottom)
            self.tiles[key].size = (cell_w, cell_h)

    def refresh(self, data: Derived, dt: float) -> None:
        now = time.time()
        self._boat = data.position
        if self._start_ts is None:
            self.timer.label = "Start in"
            self.timer.value = "--:--"
            self.timer.sub = "Set the line, then Start"
        elif now < self._start_ts:
            self.timer.label = "Start in"
            self.timer.value = fmt_clock(self._start_ts - now)
            self.timer.sub = ""
            self.timer.tone = "warn"
        else:
            self.timer.label = "Elapsed"
            self.timer.value = fmt_clock(now - self._start_ts)
            self.timer.sub = ""
            self.timer.tone = "normal"

        bsp = data.bsp
        self.tiles["bsp"].value = num(bsp)
        self.tiles["bsp"].sub = f"target {num(data.bsp_target)}" if data.bsp_target else ""
        self.tiles["bsp"].sub_value = f"{data.perf:.0f}%" if data.perf is not None else ""
        twa = data.twa
        self.tiles["twa"].value = f"{abs(twa):.0f}" if twa is not None else "---"
        self.tiles["twa"].side = "S" if (twa or 0.0) >= 0.0 else "P"
        self.tiles["tws"].value = num(data.tws, 1)
        self.tiles["hdg"].value = bearing(data.heading)

        if self._a is None or self._b is None or data.position is None:
            self.strip.headline = "Line not set"
            self.strip.detail = "Mark A and B at the ends of the start line"
            self.strip.tone = "normal"
            return
        boat = data.position
        dist = distance_to_line(boat, self._a, self._b)
        bias = line_bias(self._a, self._b, data.twd or 0.0)
        fav = favoured_end(boat, self._a, self._b, data.twd or 0.0)
        target = data.bsp_target or 0.0
        burn = dist / 1852.0 / target * 60.0 if target > 0.1 else None
        self.strip.headline = f"Line {fmt_nm(dist)} nm"
        parts = [f"bias {bias:.0f}\u00b0", f"favour the {fav} end"]
        if burn is not None:
            parts.append(f"burn {fmt_clock(burn)}")
        if self.state.mob is not None and data.position is not None:
            home = haversine_distance_m(
                data.position[0], data.position[1], self.state.mob[0], self.state.mob[1]
            )
            home_brg = math.degrees(
                initial_bearing_rad(
                    data.position[0], data.position[1], self.state.mob[0], self.state.mob[1]
                )
            )
            parts.append(f"MOB {fmt_nm(home)} nm {home_brg:03.0f}\u00b0")
        self.strip.detail = " \u00b7 ".join(parts)
        self.strip.tone = "good" if dist > 0.0 else "warn"
        for tile in self.tiles.values():
            tile.invalidate()
        self.timer.invalidate()
        self.strip.invalidate()
