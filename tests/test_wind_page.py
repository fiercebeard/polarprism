"""The helpers the wind screen uses to turn the slow history into plots."""

from __future__ import annotations

import time

from signalk.derived import Deriver
from ui.pages.wind_page import centre, downsample, unwrap, windowed


def test_windowed_keeps_only_the_window_and_relatives_time() -> None:
    series = ((0.0, 1.0), (100.0, 2.0), (400.0, 3.0))
    assert windowed(series, now=390.0, seconds=300.0) == [(-290.0, 2.0), (10.0, 3.0)]


def test_downsample_keeps_the_ends_and_the_count() -> None:
    points = [(float(i), float(i)) for i in range(100)]
    out = downsample(points, 10)
    assert len(out) == 10
    assert out[0] == points[0]
    assert out[-1] == points[-1]
    assert downsample(points, 500) == points


def test_unwrap_crosses_north_as_a_rise() -> None:
    assert unwrap([350.0, 10.0, 350.0]) == [350.0, 370.0, 350.0]


def test_unwrap_of_nothing_is_nothing() -> None:
    assert unwrap([]) == []


def test_centre_subtracts_the_mean() -> None:
    centred, mean = centre([2.0, 4.0, 6.0])
    assert mean == 4.0
    assert centred == [-2.0, 0.0, 2.0]


def test_slow_history_records_one_value_per_second() -> None:
    history = Deriver(damping_level=0).history
    start = time.time()
    for i in range(10):
        history.add_slow(start + i * 1.0, {"tws": 10.0 + i})
        history.add_slow(start + i * 1.0 + 0.5, {"tws": 99.0})
    values = history.series("tws")
    assert len(values) == 10
    assert values[0][1] == 10.0
    assert values[-1][1] == 19.0
