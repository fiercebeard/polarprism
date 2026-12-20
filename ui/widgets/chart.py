"""The chart: map tiles, the boat, its track and the route. Drag to pan."""

from __future__ import annotations

import math
import os
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

from kivy.core.image import Image as CoreImage
from kivy.graphics import Color as SetColor
from kivy.graphics import Mesh, Rectangle

from chart import tiles
from chart.geometry import (
    TILE_PX,
    lat_to_px,
    lon_to_px,
    nice_length,
    nm_per_px,
    px_to_lat,
    px_to_lon,
)
from ui.draw import dashed, fit_size, line, panel, polygon, text
from ui.palette import rgb
from ui.theme import THEME
from ui.widgets.base import is_scroll
from ui.widgets.chrome import Regions

Point = tuple[float, float]
_TEX_CACHE_MAX = 400
_SEA = {
    "day": rgb("#08192E"),
    "dusk": rgb("#050F1E"),
    "night": rgb("#0A0000"),
    "light": rgb("#BFD9EC"),
}
_GRID_DEGREES = (0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0)


def rotate(x: float, y: float, degrees: float) -> Point:
    """Turn a vector clockwise, the way a bearing is measured."""
    a = math.radians(degrees)
    return (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))


class ChartView(Regions):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.view_center: Point = (41.49, -81.7)
        self.zoom = 10
        self.boat: tuple[float, float, float, float] | None = None
        self.track: tuple[Point, ...] = ()
        self.waypoints: tuple[tuple[float, float, str], ...] = ()
        self.leg_index = 0
        self.sog = 0.0
        self.follow = True
        self.on_change: Callable[[], None] | None = None
        self._tex: OrderedDict[str, Any] = OrderedDict()
        self._drag: tuple[float, float] | None = None
        self._actions = {"in": self.zoom_in, "out": self.zoom_out, "centre": self.centre_on_boat}

    def state(self) -> tuple:
        return (
            round(self.view_center[0], 6),
            round(self.view_center[1], 6),
            self.zoom,
            self.boat,
            len(self.track),
            self.waypoints,
            self.leg_index,
            self.follow,
            round(self.sog, 2),
        )

    def set_view(self, lat: float, lon: float, zoom: int) -> None:
        self.view_center = (lat, lon)
        self.zoom = max(tiles.MIN_TILE_ZOOM, min(tiles.MAX_TILE_ZOOM, int(zoom)))
        self.invalidate()

    def move_to(self, lat: float, lon: float) -> None:
        self.view_center = (lat, lon)
        self._view_changed()

    def zoom_in(self) -> None:
        self._set_zoom(self.zoom + 1)

    def zoom_out(self) -> None:
        self._set_zoom(self.zoom - 1)

    def centre_on_boat(self) -> None:
        if self.boat is not None:
            self.follow = True
            self.view_center = (self.boat[0], self.boat[1])
            self._view_changed()

    def _set_zoom(self, zoom: int) -> None:
        zoom = max(tiles.MIN_TILE_ZOOM, min(tiles.MAX_TILE_ZOOM, zoom))
        if zoom != self.zoom:
            self.zoom = zoom
            self._view_changed()

    def _view_changed(self) -> None:
        self.invalidate()
        if self.on_change is not None:
            self.on_change()

    def _texture(self, path: str) -> Any:
        tex = self._tex.get(path)
        if tex is None:
            image = CoreImage(path)
            tex = image.texture
            if len(self._tex) >= _TEX_CACHE_MAX:
                self._tex.popitem(last=False)
            self._tex[path] = tex
        else:
            self._tex.move_to_end(path)
        return tex

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 20.0 or h < 20.0:
            return
        pal = THEME.palette
        x0, y0 = self.ax, self.ay
        z = self.zoom
        n = 1 << z
        world = float(n) * TILE_PX
        cx, cy = x0 + w / 2, y0 + h / 2
        cwx, cwy = lon_to_px(self.view_center[1], z), lat_to_px(self.view_center[0], z)

        def sx(wx: float) -> float:
            return float(cx + (wx - cwx))

        def sy(wy: float) -> float:
            return float(cy - (wy - cwy))

        SetColor(*_SEA.get(pal.key, _SEA["day"]))
        Rectangle(pos=(x0, y0), size=(w, h))
        tx0 = max(0, int((cwx - w / 2) // TILE_PX))
        tx1 = min(n - 1, int((cwx + w / 2) // TILE_PX))
        ty0 = max(0, int((cwy - h / 2) // TILE_PX))
        ty1 = min(n - 1, int((cwy + h / 2) // TILE_PX))
        layers = [tiles.LAYER_BASE] + ([tiles.LAYER_SEAMARK] if tiles.has_overlay() else [])
        for layer in layers:
            SetColor(1.0, 1.0, 1.0, 1.0)
            for ty in range(ty0, ty1 + 1):
                for tx in range(tx0, tx1 + 1):
                    path = tiles.tile_path(layer, z, tx, ty)
                    if not os.path.exists(path):
                        if layer == tiles.LAYER_BASE:
                            tiles.queue_tile_fetch(layer, z, tx, ty)
                        continue
                    left = sx(tx * TILE_PX)
                    bottom = sy((ty + 1) * TILE_PX)
                    clipped = self._clip(left, bottom, x0, y0, w, h)
                    if clipped is not None:
                        pos_px, size_px, tex_coords = clipped
                        Rectangle(
                            texture=self._texture(path),
                            pos=pos_px,
                            size=size_px,
                            tex_coords=tex_coords,
                        )

        self._grid(w, h, x0, y0, sx, sy, world, z)
        self._scale_bar(x0, y0, w)
        self._route(sx, sy, x0, y0, w, h)
        self._boat(sx, sy, x0, y0, w, h)
        self._readout(x0, y0, w, h)

        size = max(44.0, min(h * 0.13, 64.0))
        gap = size * 0.15
        self._regions = {}
        bx = x0 + w - gap - size
        by = y0 + gap
        self._draw_region(
            "centre", (bx - size - gap, by), (size, size), "Boat", False, self._pressed == "centre"
        )
        self._draw_region("out", (bx, by), (size, size), "\u2212", False, self._pressed == "out")
        self._draw_region(
            "in", (bx, by + size + gap), (size, size), "+", False, self._pressed == "in"
        )

    @staticmethod
    def _clip(
        left: float, bottom: float, x0: float, y0: float, w: float, h: float
    ) -> tuple[tuple[float, float], tuple[float, float], tuple[float, ...]] | None:
        """The part of a tile that lies inside the chart, with the texture coordinates that match.

        Tiles at the edge would otherwise spill over the controls beside the chart."""
        right, top = left + TILE_PX, bottom + TILE_PX
        cl, cr = max(left, x0), min(right, x0 + w)
        cb, ct = max(bottom, y0), min(top, y0 + h)
        if cr <= cl or ct <= cb:
            return None
        u0, u1 = (cl - left) / TILE_PX, (cr - left) / TILE_PX
        v0, v1 = (cb - bottom) / TILE_PX, (ct - bottom) / TILE_PX
        return ((cl, cb), (cr - cl, ct - cb), (u0, v0, u1, v0, u1, v1, u0, v1))

    def _grid(
        self, w: float, h: float, x0: float, y0: float, sx: Any, sy: Any, world: float, z: int
    ) -> None:
        pal = THEME.palette
        px_deg = world / 360.0
        step = _GRID_DEGREES[-1]
        for candidate in _GRID_DEGREES:
            if candidate * px_deg >= 90.0:
                step = candidate
                break
        west, east = (
            px_to_lon(lon_to_px(self.view_center[1], z) - w / 2, z),
            px_to_lon(lon_to_px(self.view_center[1], z) + w / 2, z),
        )
        south, north = (
            px_to_lat(lat_to_px(self.view_center[0], z) + h / 2, z),
            px_to_lat(lat_to_px(self.view_center[0], z) - h / 2, z),
        )
        label = max(9.0, min(12.0, h * 0.03))
        first = math.floor(west / step) * step
        lon = first
        while lon <= east:
            px = sx(lon_to_px(lon, z))
            line([px, y0, px, y0 + h], 1.0, pal.panel_border)
            text(f"{lon:.3f}\u00b0", px, y0 + label * 0.9, label, pal.muted, valign="bottom")
            lon += step
        first = math.floor(south / step) * step
        lat = first
        while lat <= north:
            py = sy(lat_to_px(lat, z))
            line([x0, py, x0 + w, py], 1.0, pal.panel_border)
            text(
                f"{lat:.3f}\u00b0",
                x0 + label * 0.6,
                py,
                label,
                pal.muted,
                halign="left",
                valign="bottom",
            )
            lat += step

    def _scale_bar(self, x0: float, y0: float, w: float) -> None:
        pal = THEME.palette
        per_px = nm_per_px(self.view_center[0], self.zoom)
        nm = nice_length(per_px * 140.0)
        length = nm / per_px
        if length > w * 0.5:
            return
        bx, by = x0 + 16.0, y0 + 18.0
        SetColor(*pal.text)
        line([bx, by, bx + length, by], 2.0, pal.text)
        line([bx, by - 5.0, bx, by + 5.0], 2.0, pal.text)
        line([bx + length, by - 5.0, bx + length, by + 5.0], 2.0, pal.text)
        text(f"{nm:g} nm", bx + length / 2, by + 9.0, 12.0, pal.text, valign="bottom")

    def _route(self, sx: Any, sy: Any, x0: float, y0: float, w: float, h: float) -> None:
        _ = (x0, y0, w, h)
        pal = THEME.palette
        points = self.waypoints
        if len(points) < 2:
            return
        screen = [
            (sx(lon_to_px(lon, self.zoom)), sy(lat_to_px(lat, self.zoom))) for lat, lon, _ in points
        ]
        for i in range(len(screen) - 1):
            active = i == self.leg_index
            if active:
                line([*screen[i], *screen[i + 1]], 3.0, pal.accent, glow=not pal.night)
            else:
                dashed(screen[i], screen[i + 1], 1.5, pal.layline, 8.0, 5.0)
        for i, (_lat, _lon, name) in enumerate(points):
            px, py = screen[i]
            r = 6.0
            panel(
                (px - r, py - r),
                (2 * r, 2 * r),
                r,
                pal.heading if i == self.leg_index + 1 else pal.muted,
                None,
                0.0,
                None,
            )
            if name and i != self.leg_index:
                text(name, px + r * 1.6, py, 12.0, pal.text, halign="left")

    def _boat(self, sx: Any, sy: Any, x0: float, y0: float, w: float, h: float) -> None:
        pal = THEME.palette
        if len(self.track) >= 2:
            trail: list[float] = []
            margin = 60.0
            for lat, lon in self.track:
                px, py = sx(lon_to_px(lon, self.zoom)), sy(lat_to_px(lat, self.zoom))
                if x0 - margin <= px <= x0 + w + margin and y0 - margin <= py <= y0 + h + margin:
                    trail.extend((px, py))
            if len(trail) >= 4:
                line(trail, 2.0, pal.cog)
        if self.boat is None:
            return
        lat, lon, heading, cog = self.boat
        px, py = sx(lon_to_px(lon, self.zoom)), sy(lat_to_px(lat, self.zoom))
        if self.sog > 0.5:
            reach = self.sog / 60.0 / nm_per_px(lat, self.zoom)
            bx, by = rotate(0.0, reach, cog)
            dashed((px, py), (px + bx, py + by), 2.0, pal.cog, 7.0, 5.0)
        r = 13.0
        shape = ((0.0, 1.7), (0.6, 0.1), (0.45, -1.2), (-0.45, -1.2), (-0.6, 0.1))
        pts = []
        for ux, uy in shape:
            rx, ry = rotate(ux * r, uy * r, heading)
            pts.append((px + rx, py + ry))
        polygon(pts, pal.heading)
        circle_px = 2.5
        verts = [px, py, 0.0, 0.0]
        count = 10
        for i in range(count + 1):
            a = math.tau * i / count
            verts.extend((px + circle_px * math.cos(a), py + circle_px * math.sin(a), 0.0, 0.0))
        Mesh(vertices=verts, indices=list(range(count + 2)), mode="triangle_fan")

    def _readout(self, x0: float, y0: float, w: float, h: float) -> None:
        pal = THEME.palette
        lat, lon = self.view_center if self.boat is None else (self.boat[0], self.boat[1])
        ns = "N" if lat >= 0 else "S"
        ew = "E" if lon >= 0 else "W"
        label = f"{abs(lat):.4f}\u00b0 {ns}   {abs(lon):.4f}\u00b0 {ew}   zoom {self.zoom}"
        size = max(10.0, min(13.0, h * 0.03))
        tw = fit_size(label, size, w * 0.7)
        text(label, x0 + 14.0, y0 + h - 14.0, tw, pal.text, halign="left", valign="top")

    def on_touch_down(self, touch: Any) -> bool:
        if super().on_touch_down(touch):
            return True
        if not self.collide_point(*touch.pos):
            return False
        if is_scroll(touch):
            if touch.button == "scrollup":
                self.zoom_in()
            elif touch.button == "scrolldown":
                self.zoom_out()
            return True
        touch.grab(self)
        self._drag = (float(touch.x), float(touch.y))
        return True

    def on_touch_move(self, touch: Any) -> bool:
        if self._drag is None or touch.grab_current is not self:
            return bool(super().on_touch_move(touch))
        last_x, last_y = self._drag
        dx, dy = touch.x - last_x, touch.y - last_y
        self._drag = (float(touch.x), float(touch.y))
        if dx == 0.0 and dy == 0.0:
            return True
        self.follow = False
        wx = lon_to_px(self.view_center[1], self.zoom) - dx
        wy = lat_to_px(self.view_center[0], self.zoom) + dy
        self.view_center = (px_to_lat(wy, self.zoom), px_to_lon(wx, self.zoom))
        self._view_changed()
        return True

    def on_touch_up(self, touch: Any) -> bool:
        if touch.grab_current is self and self._drag is not None:
            touch.ungrab(self)
            self._drag = None
            return True
        return bool(super().on_touch_up(touch))
