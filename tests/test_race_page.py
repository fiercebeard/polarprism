"""The clock and start-line geometry of the race screen."""

from __future__ import annotations

from ui.pages.race_page import distance_to_line, favoured_end, fmt_clock, line_bias


def test_clock_formats_minutes_then_hours() -> None:
    assert fmt_clock(None) == "--:--"
    assert fmt_clock(0) == "00:00"
    assert fmt_clock(95) == "01:35"
    assert fmt_clock(3725) == "1:02:05"


def test_distance_to_the_line_is_the_cross_track_between_the_ends() -> None:
    a = (41.5, -81.7)
    b = (41.5, -81.6)
    boat = (41.52, -81.65)
    direct = distance_to_line(boat, a, b)
    assert direct > 0.0
    assert abs(direct - 2224.0) < 50.0


def test_beyond_the_ends_it_is_the_distance_to_the_nearest_end() -> None:
    a = (41.5, -81.7)
    b = (41.5, -81.6)
    past = (41.5, -81.5)
    from routes.parser import haversine_distance_m

    assert distance_to_line(past, a, b) == haversine_distance_m(past[0], past[1], b[0], b[1])


def test_line_bias_is_zero_when_the_wind_is_along_the_line() -> None:
    a = (41.5, -81.7)
    b = (41.6, -81.7)
    assert line_bias(a, b, 0.0) < 1.0
    assert abs(line_bias(a, b, 90.0) - 90.0) < 1.0


def test_the_upwind_end_is_the_favoured_one() -> None:
    a = (41.40, -81.70)
    b = (41.45, -81.60)
    boat = (41.30, -81.65)
    assert favoured_end(boat, a, b, 0.0) == "B"
    assert favoured_end(boat, a, b, 180.0) == "A"


def test_bias_stays_within_quarter_turns() -> None:
    for twd in range(0, 360, 17):
        assert 0.0 <= line_bias((41.5, -81.7), (41.9, -81.2), twd) <= 90.0
