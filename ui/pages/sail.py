"""The home screen: what the wind is doing and how the boat is sailing."""

from __future__ import annotations

from typing import Any

from ui.format import num, percent, wind_angle
from ui.pages.base import Page, SailData
from ui.widgets.backdrop import Backdrop
from ui.widgets.controls import AdviceStrip, Segmented
from ui.widgets.dial import Dial
from ui.widgets.tile import DataTile


class SailPage(Page):
    """The rose in the middle, one tile at each corner, and the advice strip below."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.backdrop = Backdrop()
        self.dial = Dial()
        self.strip = AdviceStrip()
        self.clutter = Segmented(
            options=("Steer", "Tactical", "All"),
            index=self.dial.clutter - 1,
            on_change=self._set_clutter,
        )
        self.tiles: dict[str, DataTile] = {key: DataTile() for key in ("bsp", "twa", "tws", "vmg")}
        for key, (label, unit) in {
            "bsp": ("Boat speed", "kts"),
            "twa": ("Wind angle", "\u00b0"),
            "tws": ("True wind", "kts"),
            "vmg": ("VMG", "kts"),
        }.items():
            self.tiles[key].label = label
            self.tiles[key].unit = unit
        for child in (self.backdrop, self.dial, self.strip, self.clutter, *self.tiles.values()):
            self.add_widget(child)

    def _set_clutter(self, index: int) -> None:
        self.dial.clutter = index + 1
        self.dial.invalidate()

    def relayout(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        gap = max(6.0, 10.0 * self.scale.factor)
        self.backdrop.pos = (0.0, 0.0)
        self.backdrop.size = (w, h)
        strip_h = min(h * 0.15, max(self.scale.target, h * 0.10))
        seg_w = min(w * 0.30, self.scale.target * 4.2)
        self.clutter.pos = (w - gap - seg_w, gap)
        self.clutter.size = (seg_w, strip_h)
        self.strip.pos = (gap, gap)
        self.strip.size = (w - seg_w - 3 * gap, strip_h)
        body_y = gap + strip_h + gap
        body_h = h - body_y - gap
        left_w = w * 0.215
        right_w = w * 0.17
        side = max(40.0, min(body_h, w - left_w - right_w - 4 * gap))
        self.dial.pos = (w / 2 - side / 2, body_y + (body_h - side) / 2)
        self.dial.size = (side, side)
        tile_h = max(20.0, (body_h - gap) / 2)
        self.tiles["bsp"].pos = (gap, body_y + tile_h + gap)
        self.tiles["bsp"].size = (left_w, tile_h)
        self.tiles["twa"].pos = (gap, body_y)
        self.tiles["twa"].size = (left_w, tile_h)
        self.tiles["tws"].pos = (w - gap - right_w, body_y + tile_h + gap)
        self.tiles["tws"].size = (right_w, tile_h)
        self.tiles["vmg"].pos = (w - gap - right_w, body_y)
        self.tiles["vmg"].size = (right_w, tile_h)

    def refresh(self, data: SailData, dt: float) -> None:
        stale = data.stale

        def live(key: str, value: float | None) -> float | None:
            return None if key in stale else value

        dial = self.dial
        dial.heading = live("heading", data.heading)
        dial.cog = live("cog", data.cog)
        dial.twa = live("twa", data.twa)
        dial.awa = live("awa", data.awa)
        dial.target_twa = data.twa_target
        dial.tws = data.tws
        dial.shift_range = data.shift_range
        dial.waypoint = data.waypoint_bearing
        dial.tick(dt)

        bsp = live("bsp", data.bsp)
        target = data.bsp_target
        bsp_tile = self.tiles["bsp"]
        bsp_tile.value = num(bsp)
        bsp_tile.tone = "stale" if "bsp" in stale else "normal"
        bsp_tile.sub = f"target {num(target)}" if target is not None else ""
        bsp_tile.sub_value = percent(data.perf)
        bsp_tile.sub_tone = "good" if (data.perf or 100.0) >= 95.0 else "warn"
        bsp_tile.trend = data.bsp_trend

        twa = live("twa", data.twa)
        twa_tile = self.tiles["twa"]
        twa_tile.value = wind_angle(twa).split(" ")[0] if twa is not None else "---"
        twa_tile.side = "S" if (twa or 0.0) >= 0.0 else "P"
        twa_tile.tone = "stale" if "twa" in stale else "normal"
        twa_tile.sub = f"target {abs(data.twa_target):.0f}" if data.twa_target is not None else ""
        gap = (
            abs(twa) - abs(data.twa_target)
            if twa is not None and data.twa_target is not None
            else None
        )
        twa_tile.sub_value = (
            f"{abs(gap):.0f} {'high' if gap < 0 else 'low'}" if gap is not None else ""
        )
        twa_tile.sub_tone = "normal"

        tws_tile = self.tiles["tws"]
        tws_tile.value = num(live("tws", data.tws), 1)
        tws_tile.sub = "apparent"
        tws_tile.sub_value = num(data.aws, 1)
        tws_tile.trend = data.tws_trend
        tws_tile.tone = "stale" if "tws" in stale else "normal"

        vmg_tile = self.tiles["vmg"]
        vmg_tile.value = num(data.vmg)
        vmg_tile.sub = "VMC"
        vmg_tile.sub_value = num(data.vmc)

        self.strip.headline = data.advice
        self.strip.detail = data.advice_detail
        self.strip.tone = data.advice_tone
        for widget in (self.dial, self.strip, *self.tiles.values()):
            widget.invalidate()
