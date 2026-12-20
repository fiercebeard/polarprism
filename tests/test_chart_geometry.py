"""Positions on the chart, in tile pixels of the Web Mercator projection."""

from __future__ import annotations

import math

import pytest

from chart.geometry import (
    lat_to_px,
    lon_to_px,
    metres_per_px,
    nice_length,
    nm_per_px,
    px_to_lat,
    px_to_lon,
)


def test_equator_and_greenwich_are_the_origin_of_the_map() -> None:
    assert lon_to_px(-180.0, 10) == 0.0
    assert lat_to_px(0.0, 10) == pytest.approx(131072.0)


def test_round_trip_through_pixels() -> None:
    lat, lon = 41.5193, -81.75
    z = 12
    assert px_to_lat(lat_to_px(lat, z), z) == pytest.approx(lat, abs=1e-6)
    assert px_to_lon(lon_to_px(lon, z), z) == pytest.approx(lon, abs=1e-6)


def test_north_is_up() -> None:
    assert lat_to_px(50.0, 10) < lat_to_px(40.0, 10)
    assert lon_to_px(-80.0, 10) > lon_to_px(-81.0, 10)


def test_scale_halves_with_each_zoom_level() -> None:
    per_px = metres_per_px(41.5, 10)
    assert metres_per_px(41.5, 11) == pytest.approx(per_px / 2.0)
    assert nm_per_px(41.5, 10) == pytest.approx(per_px / 1852.0)
    assert 0.05 < nm_per_px(41.5, 10) < 0.1


def test_nice_length_rounds_up_to_a_step() -> None:
    assert nice_length(0.0) == 0.01
    assert nice_length(0.13) == 0.2
    assert nice_length(7.0) == 10.0
    assert nice_length(100.0) == 50.0


def test_poles_are_clamped() -> None:
    assert lat_to_px(90.0, 5) == lat_to_px(85.05112878, 5)
    assert not math.isnan(lat_to_px(89.9, 5))
