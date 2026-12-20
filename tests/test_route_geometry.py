"""Cross-track geometry of a point against a route leg."""

from __future__ import annotations

from routes.parser import (
    haversine_distance_m,
    initial_bearing_rad,
    point_to_segment_bearing_and_distance,
)

START = (0.0, 0.0)
END = (0.0, 1.0)


def test_point_on_the_leg_has_no_cross_track_error() -> None:
    bearing, perp, cross = point_to_segment_bearing_and_distance(0.0, 0.5, *START, *END)
    assert abs(cross) < 0.01
    assert perp < 0.01
    assert bearing == initial_bearing_rad(0.0, 0.5, *END)


def test_cross_track_error_is_in_metres() -> None:
    _, _, cross = point_to_segment_bearing_and_distance(0.001, 0.5, *START, *END)
    expected = haversine_distance_m(0.0, 0.5, 0.001, 0.5)
    assert abs(abs(cross) - expected) < 0.5


def test_cross_track_error_is_signed_by_side() -> None:
    _, _, north = point_to_segment_bearing_and_distance(0.001, 0.5, *START, *END)
    _, _, south = point_to_segment_bearing_and_distance(-0.001, 0.5, *START, *END)
    assert north < 0.0
    assert south > 0.0
    assert abs(north + south) < 0.5


def test_perpendicular_distance_matches_cross_track_error() -> None:
    _, perp, cross = point_to_segment_bearing_and_distance(-0.002, 0.25, *START, *END)
    assert abs(perp - abs(cross)) < 0.5
