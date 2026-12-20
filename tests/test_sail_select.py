"""The sail selection table is looked up by the values in its own rows and columns."""

from __future__ import annotations

import os

from boatpolars.parser import load_sailselect, lookup_recommended_sail


def _table() -> dict:
    tws_list = [6.0, 8.0, 10.0, 12.0, 14.0, 16.0]
    rows = []
    for twa in (30.0, 45.0, 60.0, 90.0, 120.0, 150.0, 180.0):
        rows.append((twa, [int(twa) + i for i in range(len(tws_list))]))
    return {"tws_list": tws_list, "rows": rows}


SAILDEF = {v: f"Sail {v}" for v in range(30, 190)}


def test_wind_speed_selects_the_column() -> None:
    polar_twas = [
        0.0,
        10.0,
        20.0,
        30.0,
        40.0,
        50.0,
        60.0,
        70.0,
        80.0,
        90.0,
        100.0,
        110.0,
        120.0,
        130.0,
        140.0,
        150.0,
        160.0,
        170.0,
        180.0,
    ]
    sail = lookup_recommended_sail(_table(), SAILDEF, polar_twas, 45.0, 15.0)
    assert sail == "Sail 49"


def test_nearest_column_wins_when_the_wind_is_between_two() -> None:
    assert lookup_recommended_sail(_table(), SAILDEF, [0.0, 180.0], 45.0, 9.0) == "Sail 46"
    assert lookup_recommended_sail(_table(), SAILDEF, [0.0, 180.0], 45.0, 7.0) == "Sail 45"


def test_angle_selects_the_row_by_value_not_by_position() -> None:
    assert lookup_recommended_sail(_table(), SAILDEF, [0.0, 180.0], 40.0, 6.0) == "Sail 45"
    assert lookup_recommended_sail(_table(), SAILDEF, [0.0, 180.0], 100.0, 6.0) == "Sail 90"


def test_port_tack_uses_the_same_row_as_starboard() -> None:
    stbd = lookup_recommended_sail(_table(), SAILDEF, [0.0, 180.0], 60.0, 6.0)
    port = lookup_recommended_sail(_table(), SAILDEF, [0.0, 180.0], -60.0, 6.0)
    assert stbd == port == "Sail 60"


def test_nothing_to_recommend() -> None:
    assert lookup_recommended_sail(None, SAILDEF, [0.0, 180.0], 45.0, 10.0) is None
    assert lookup_recommended_sail(_table(), SAILDEF, [], 45.0, 10.0) is None


def test_bundled_table_is_read_by_value() -> None:
    path = os.path.join("polars", "example_J105_BestPerf.sailselect")
    data = load_sailselect(path)
    assert data is not None
    saildef = {1: "Upwind", 2: "Downwind"}
    assert lookup_recommended_sail(data, saildef, [0.0, 180.0], 40.0, 23.0) == "Upwind"
    assert lookup_recommended_sail(data, saildef, [0.0, 180.0], 150.0, 6.0) == "Downwind"
