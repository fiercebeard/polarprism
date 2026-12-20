"""The chart screen: where the boat is, where it is going, and the route."""

from __future__ import annotations

import math
import time
from typing import Any

from routes.parser import Route, Waypoint
from ui.format import bearing
from ui.pages.base import Page
from ui.widgets.backdrop import Backdrop
from ui.widgets.chart import ChartView
from ui.widgets.controls import BigButton
from ui.widgets.tile import DataTile


def fmt_latlon(lat: float | None, lon: float | None) -> str:
    if lat is None or lon is None:
        return "---"
    return f"{abs(lat):.4f}\u00b0{'N' if lat >= 0 else 'S'}  {abs(lon):.4f}\u00b0{'E' if lon >= 0 else 'W'}"


def fmt_hours(seconds: float | None) -> str:
    if seconds is None or seconds < 0.0:
        return "---"
    hours, rem = divmod(int(seconds), 3600)
    mins = rem // 60
    return f"{hours:d}:{mins:02d}"


def fmt_nm(metres: float | None) -> str:
    if metres is None:
        return "---"
    nm = metres / 1852.0
    return f"{nm:.2f}" if nm < 10.0 else f"{nm:.1f}"


class ChartPage(Page):
    def __init__(self, state: Any, config: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.state = state
        self.config = config
        self.backdrop = Backdrop()
        self.chart = ChartView()
        self.chart.on_change = self._remember_view
        self.tiles = {key: DataTile() for key in ("wp", "dist", "xte", "eta")}
        for key, (label, unit) in {
            "wp": ("To waypoint", "\u00b0 true"),
            "dist": ("Range", "nm"),
            "xte": ("Off course", "nm"),
            "eta": ("Time to go", "h:mm"),
        }.items():
            self.tiles[key].label = label
            self.tiles[key].unit = unit
        self.buttons = {
            key: BigButton(label, on_release=callback)
            for key, label, callback in (
                ("route", "Route", self.cycle_route),
                ("next", "Next leg", self.next_leg),
                ("mark", "Mark", self.mark_position),
                ("save", "Save route", self.save_route),
            )
        }
        for child in (self.backdrop, self.chart, *self.tiles.values(), *self.buttons.values()):
            self.add_widget(child)
        self._view_at = 0.0
        self._route_at = 0.0
        self._vmc: float | None = None

    def relayout(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        gap = max(6.0, 10.0 * self.scale.factor)
        self.backdrop.pos = (0.0, 0.0)
        self.backdrop.size = (w, h)
        side_w = max(self.scale.target * 3.0, w * 0.24)
        chart_w = w - side_w - 2 * gap
        self.chart.pos = (gap, gap)
        self.chart.size = (chart_w, h - 2 * gap)
        x = gap + chart_w + gap
        bw = side_w
        rows = 4
        area_h = h - 2 * gap
        btn_h = max(self.scale.target, area_h * 0.11)
        tile_h = (area_h - 2 * btn_h - 3 * gap - (rows - 1) * gap) / rows
        for i, key in enumerate(("wp", "dist", "xte", "eta")):
            self.tiles[key].pos = (x, h - gap - (i + 1) * tile_h - i * gap)
            self.tiles[key].size = (bw, tile_h)
        half = (bw - gap) / 2
        top_row = gap + btn_h + gap
        for key, pos in (
            ("route", (x, top_row)),
            ("next", (x + half + gap, top_row)),
            ("mark", (x, gap)),
            ("save", (x + half + gap, gap)),
        ):
            self.buttons[key].pos = pos
            self.buttons[key].size = (half, btn_h)

    def _remember_view(self) -> None:
        self.state.chart_center_lat = self.chart.view_center[0]
        self.state.chart_center_lon = self.chart.view_center[1]
        self.state.chart_zoom = self.chart.zoom

    def _route(self) -> Route | None:
        route = self.state.routes.get(self.state.route_active)
        return route if isinstance(route, Route) else None

    def _refresh_route(self, now: float) -> None:
        from signalk.models import _refresh_route_cache

        _refresh_route_cache(self.state, self._vmc)
        self._route_at = now
        route = self._route()
        if route is None:
            self.chart.waypoints = ()
            return
        self.chart.waypoints = tuple((wp.lat, wp.lon, wp.name) for wp in route.waypoints)
        self.chart.leg_index = int(self.state.route_leg_index)

    def cycle_route(self) -> None:
        names = self.state.route_names
        if not names:
            return
        i = names.index(self.state.route_active) if self.state.route_active in names else -1
        self.state.route_active = names[(i + 1) % len(names)]
        self.state.route_leg_index = 0
        self._refresh_route(time.time())
        self.buttons["route"].label = f"Route: {self.state.route_active[:14]}"

    def next_leg(self) -> None:
        route = self._route()
        if route is None:
            return
        self.state.route_leg_index = min(route.leg_count() - 1, int(self.state.route_leg_index) + 1)
        self._refresh_route(time.time())

    def mark_position(self) -> None:
        lat, lon = self.state.position.get("lat"), self.state.position.get("lon")
        if lat is None or lon is None:
            return
        marks = self.state.route_scratch_waypoints
        marks.append(Waypoint(float(lat), float(lon), f"Mark {len(marks) + 1}"))
        self.buttons["mark"].label = f"Mark ({len(marks)})"

    def save_route(self) -> None:
        marks = self.state.route_scratch_waypoints
        if len(marks) < 2:
            return
        from routes.gpx import write_gpx

        name = f"marks_{time.strftime('%Y%m%d_%H%M')}"
        path = f"{self.config.routes_dir}/{name}.gpx"
        write_gpx(path, Route(name, list(marks)))
        self.state.routes[name] = Route(name, list(marks), path)
        self.state.route_names.append(name)
        self.state.route_active = name
        self.state.route_leg_index = 0
        self.state.route_scratch_waypoints = []
        self.buttons["mark"].label = "Mark"
        self.buttons["route"].label = f"Route: {name}"

    def refresh(self, data: Any, dt: float) -> None:
        now = time.time()
        lat, lon = self.state.position.get("lat"), self.state.position.get("lon")
        self.chart.boat = (
            (float(lat), float(lon), data.heading or 0.0, data.cog or 0.0)
            if lat is not None and lon is not None
            else None
        )
        self.chart.sog = data.sog or 0.0
        self.chart.track = data.track
        self._vmc = data.vmc
        if self._view_at == 0.0:
            self.chart.set_view(
                float(self.state.chart_center_lat),
                float(self.state.chart_center_lon),
                int(self.state.chart_zoom),
            )
        self._view_at = now
        if self.chart.follow and self.chart.boat is not None:
            self.chart.move_to(self.chart.boat[0], self.chart.boat[1])
        if now - self._route_at >= 1.0:
            self._refresh_route(now)
            self._update_tiles()
        self.chart.invalidate()

    def _update_tiles(self) -> None:
        st = self.state
        route = self._route()
        name = st.route_next_wp_name if route is not None else ""
        self.tiles["wp"].value = bearing(
            None
            if st.route_next_wp_bearing_rad is None
            else math.degrees(st.route_next_wp_bearing_rad)
        ).replace("\u00b0", "")
        self.tiles["wp"].sub = name[:22]
        self.tiles["dist"].value = fmt_nm(st.route_next_wp_distance_m)
        self.tiles["dist"].sub = "to go"
        self.tiles["dist"].sub_value = (
            f"{st.route_remaining_nm:.1f} nm" if route is not None else ""
        )
        cross = self._cross_track()
        self.tiles["xte"].value = fmt_nm(abs(cross)) if cross is not None else "---"
        self.tiles["xte"].side = None
        self.tiles["xte"].sub = (
            "left" if (cross or 0.0) < 0.0 else "right" if cross is not None else ""
        )
        self.tiles["xte"].sub_tone = "normal"
        self.tiles["eta"].value = fmt_hours(st.route_eta_s)
        self.tiles["eta"].sub = "at"
        self.tiles["eta"].sub_value = f"{(self._vmc or 0.0):.1f} kts"
        for tile in self.tiles.values():
            tile.invalidate()

    def _cross_track(self) -> float | None:
        route = self._route()
        lat, lon = self.state.position.get("lat"), self.state.position.get("lon")
        if route is None or lat is None or lon is None:
            return None
        from routes.parser import point_to_segment_bearing_and_distance

        i = min(int(self.state.route_leg_index), route.leg_count() - 1)
        a, b = route.waypoints[i], route.waypoints[i + 1]
        _, _, cross = point_to_segment_bearing_and_distance(
            float(lat), float(lon), a.lat, a.lon, b.lat, b.lon
        )
        return cross
