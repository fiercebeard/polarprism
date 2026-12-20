"""Replay must feed the freshness bookkeeping that hides stale values."""

from __future__ import annotations

from replay.engine import ReplaySession
from signalk.models import State, signal_age

PRESENT = (
    "headingTrue",
    "cogTrue",
    "speedOverGround",
    "speedThroughWater",
    "windAngleApparent",
    "windAngleTrue",
    "windSpeedApparent",
    "windSpeedTrue",
)


def _entry() -> dict:
    return {
        "ts": "2026-07-07T22:53:37.279555+00:00",
        "position": {"lat": 41.5193, "lon": -81.75},
        "headingTrue": 337.2,
        "cogTrue": 326.8,
        "sog": 5.13,
        "stw": 5.29,
        "twa": 78.3,
        "tws": 7.1,
        "awa": 46.0,
        "aws": 9.7,
        "sailing_state": "sailing",
        "active_sails": ["Jib"],
        "polar_name": "TEST",
    }


def _session() -> ReplaySession:
    return ReplaySession.__new__(ReplaySession)


def test_applied_entry_marks_every_present_signal_fresh() -> None:
    state = State()
    _session()._apply_entry(state, _entry())
    for key in PRESENT:
        age = signal_age(state, key)
        assert age is not None, key
        assert age < 1.0, key


def test_absent_signals_stay_unmarked() -> None:
    state = State()
    entry = _entry()
    entry["awa"] = None
    entry["aws"] = None
    _session()._apply_entry(state, entry)
    assert "windAngleApparent" not in state.last_update
    assert "windSpeedApparent" not in state.last_update
    assert "headingMagnetic" not in state.last_update


def test_true_wind_comes_from_replay_like_every_other_signal() -> None:
    state = State()
    _session()._apply_entry(state, _entry())
    assert state.sources["windAngleTrue"] == "replay"
    assert state.sources["windSpeedTrue"] == "replay"


def test_event_entries_mark_nothing_fresh() -> None:
    state = State()
    _session()._apply_entry(state, {"ts": "2026-07-07T22:53:37+00:00", "event": "log_start"})
    assert state.last_update == {}
