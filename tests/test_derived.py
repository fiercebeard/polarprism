"""The per-frame snapshot screens read: units, signs, targets, staleness and damping."""

from __future__ import annotations

import math
import time

from boatpolars.parser import PolarData
from signalk.derived import (
    Derived,
    Deriver,
    History,
    Smoother,
    damping_tau,
    recommend,
    signed_deg,
    wrap360,
)
from signalk.models import MS_TO_KNOTS, State

KTS = 1.0 / MS_TO_KNOTS


def _polar() -> PolarData:
    twas = [0.0, 30.0, 40.0, 45.0, 50.0, 60.0, 90.0, 120.0, 135.0, 150.0, 180.0]
    twss = [6.0, 10.0, 16.0]
    shape = {
        0.0: 0.1,
        30.0: 0.5,
        40.0: 0.95,
        45.0: 1.0,
        50.0: 0.99,
        60.0: 0.96,
        90.0: 0.92,
        120.0: 0.95,
        135.0: 1.0,
        150.0: 0.97,
        180.0: 0.7,
    }
    grid = {t: {tw: shape[t] * (3.0 + 0.3 * tw) for tw in twss} for t in twas}
    return PolarData("test", twas, twss, grid)


def _state(
    heading: float = 247.0, twd: float = 285.0, tws: float = 12.0, stw: float = 6.5
) -> State:
    st = State()
    now = time.time()
    values = {
        "headingTrue": math.radians(heading),
        "cogTrue": math.radians(heading + 4.0),
        "speedThroughWater": stw * KTS,
        "speedOverGround": 6.2 * KTS,
        "windAngleTrue": math.radians(signed_deg(twd - heading)),
        "windSpeedTrue": tws * KTS,
    }
    st.values.update(values)
    for key in values:
        st.last_update[key] = now
    st.polar_data["test"] = _polar()
    st.polar_active = "test"
    return st


def _snapshot(st: State, **kwargs: float | int) -> Derived:
    deriver = Deriver(**kwargs)  # type: ignore[arg-type]
    return deriver.snapshot(st, time.time(), 0.05)


def test_values_come_out_in_knots_and_degrees_true() -> None:
    d = _snapshot(_state())
    assert d.heading is not None and abs(d.heading - 247.0) < 1e-6
    assert abs(d.tws - 12.0) < 1e-6
    assert abs(d.bsp - 6.5) < 1e-6
    assert abs(d.sog - 6.2) < 1e-6


def test_starboard_is_positive_and_the_opposite_tack_is_computed() -> None:
    d = _snapshot(_state())
    assert d.twa is not None and abs(d.twa - 38.0) < 1e-6
    assert d.next_tack is not None and abs(d.next_tack - 323.0) < 1e-6
    assert d.twd is not None and abs(d.twd - 285.0) < 1e-6


def test_port_tack_is_negative_and_the_target_follows_the_tack() -> None:
    d = _snapshot(_state(twd=200.0))
    assert d.twa is not None and abs(d.twa - (-47.0)) < 1e-6
    assert d.twa_target is not None and d.twa_target < 0.0


def test_target_speed_and_performance_come_from_the_polar() -> None:
    d = _snapshot(_state())
    assert d.bsp_target is not None and d.bsp_target > 0.0
    assert d.perf is not None and abs(d.perf - 6.5 / d.bsp_target * 100.0) < 1e-6
    assert d.vmg is not None and d.vmg > 0.0


def test_without_a_polar_there_are_no_targets() -> None:
    st = _state()
    st.polar_active = ""
    d = _snapshot(st)
    assert d.bsp_target is None
    assert d.twa_target is None
    assert d.perf is None
    assert d.bsp is not None


def test_old_values_are_flagged_stale() -> None:
    st = _state()
    st.last_update["windAngleTrue"] = time.time() - 30.0
    st.last_update["windSpeedTrue"] = time.time() - 30.0
    d = _snapshot(st)
    assert {"twa", "tws"} <= d.stale
    assert "bsp" not in d.stale


def test_damping_eases_towards_a_new_value() -> None:
    deriver = Deriver(damping_level=6)
    st = _state(heading=100.0)
    now = time.time()
    deriver.snapshot(st, now, 0.05)
    st.values["headingTrue"] = math.radians(140.0)
    d = deriver.snapshot(st, now + 0.05, 0.05)
    assert d.heading is not None and 100.0 < d.heading < 140.0
    for _ in range(200):
        d = deriver.snapshot(st, now + 0.05, 0.05)
    assert d.heading is not None and abs(d.heading - 140.0) < 0.5


def test_no_damping_shows_the_raw_value() -> None:
    d = _snapshot(_state(heading=100.0), damping_level=0)
    assert d.heading is not None and abs(d.heading - 100.0) < 1e-6
    assert damping_tau(0) == 0.0
    assert damping_tau(99) == damping_tau(9)


def test_damping_crosses_north_the_short_way() -> None:
    smooth = Smoother(1.0)
    first = smooth.update("heading", 350.0, 0.05, True)
    second = smooth.update("heading", 10.0, 0.05, True)
    assert first == 350.0
    assert second is not None and 350.0 < second <= 360.0


def test_history_gives_a_wind_shift_band_and_trends() -> None:
    deriver = Deriver(damping_level=0)
    now = time.time()
    for i in range(40):
        st = _state(heading=247.0, twd=282.0 + i * 0.2)
        d = deriver.snapshot(st, now + i * 0.2, 0.2)
    assert d.shift_range is not None
    lo, hi = d.shift_range
    assert 0.0 < hi - lo < 180.0
    assert len(d.tws_trend) > 1
    assert len(d.bsp_trend) <= 48


def test_steady_wind_has_no_shift_band() -> None:
    history = History()
    for i in range(10):
        history.add(float(i), 285.0, 12.0, 6.0)
    assert history.wind_shift(10.0) is None


def test_smoother_forgets_a_value_that_disappears() -> None:
    smooth = Smoother(1.0)
    smooth.update("twa", 40.0, 0.05)
    assert smooth.update("twa", None, 0.05) is None
    assert smooth.update("twa", 60.0, 0.05) == 60.0


def test_angle_helpers() -> None:
    assert wrap360(-10.0) == 350.0
    assert signed_deg(190.0) == -170.0
    assert signed_deg(-190.0) == 170.0


def test_recommend_without_waypoint_uses_vmg() -> None:
    text, detail, tone = recommend(38.0, 12.0, 247.0, None, _polar())
    assert text == "On a good upwind angle"
    assert tone == "good"
    assert "VMG" in detail
    text, _, tone = recommend(20.0, 12.0, 247.0, None, _polar())
    assert text.startswith("Bear away")
    assert tone == "normal"
    text, _, _ = recommend(60.0, 12.0, 247.0, None, _polar())
    assert text.startswith("Head up")
    text, _, _ = recommend(170.0, 12.0, 247.0, None, _polar())
    assert text.startswith("Head up")


def test_recommend_with_waypoint_uses_vmc_and_asks_for_a_tack() -> None:
    st = _state()
    st.route_active = "r"
    st.routes["r"] = object()
    st.route_next_wp_bearing_rad = math.radians(120.0)
    d = _snapshot(st)
    assert d.waypoint_bearing is not None and abs(d.waypoint_bearing - 120.0) < 1e-6
    assert d.vmc is not None
    assert d.advice
    assert d.advice_tone in ("good", "normal", "warn")


def test_without_wind_there_is_no_advice() -> None:
    st = State()
    st.values["headingTrue"] = 1.0
    st.last_update["headingTrue"] = time.time()
    d = _snapshot(st)
    assert d.advice == ""
    assert d.advice_tone == "normal"
    assert d.twa is None


def test_advice_holds_its_text_between_refreshes() -> None:
    deriver = Deriver(damping_level=0)
    st = _state()
    now = time.time()
    first = deriver.snapshot(st, now, 0.05)
    st.values["windAngleTrue"] = math.radians(10.0)
    second = deriver.snapshot(st, now + 0.1, 0.05)
    assert first.advice == second.advice
    third = deriver.snapshot(st, now + 2.0, 0.05)
    assert third.advice != first.advice
