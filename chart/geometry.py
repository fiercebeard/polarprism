"""Positions on the chart, in tile pixels of the Web Mercator projection."""

from __future__ import annotations

import math

TILE_PX = 256.0
EARTH_EQUATOR_M = 40075016.686
METRES_PER_NM = 1852.0


def _world_px(zoom: int) -> float:
    return float(1 << zoom) * TILE_PX


def lon_to_px(lon: float, zoom: int) -> float:
    return (lon + 180.0) / 360.0 * _world_px(zoom)


def lat_to_px(lat: float, zoom: int) -> float:
    lat_rad = math.radians(max(-85.05112878, min(85.05112878, lat)))
    return (
        (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi)
        / 2.0
        * _world_px(zoom)
    )


def px_to_lon(px: float, zoom: int) -> float:
    return px / _world_px(zoom) * 360.0 - 180.0


def px_to_lat(py: float, zoom: int) -> float:
    world = _world_px(zoom)
    return math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * py / world))))


def metres_per_px(lat: float, zoom: int) -> float:
    """Ground size of one screen pixel at this latitude."""
    return EARTH_EQUATOR_M * math.cos(math.radians(lat)) / _world_px(zoom)


def nm_per_px(lat: float, zoom: int) -> float:
    return metres_per_px(lat, zoom) / METRES_PER_NM


def nice_length(nm: float) -> float:
    """A round distance close to ``nm``, for scale bars and grid spacings."""
    steps = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0)
    for step in steps:
        if step >= nm:
            return step
    return steps[-1]
