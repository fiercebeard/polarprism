"""The alarms that shout on the status bar."""

from __future__ import annotations

import time

from signalk.alarms import banner, evaluate
from signalk.models import State


class _Config:
    depth_alarm_m = 2.0


def _state() -> State:
    state = State()
    state.connected = True
    state.values["cogTrue"] = 1.0
    state.last_update["cogTrue"] = time.time()
    return state


def test_no_alarms_when_link_and_position_are_healthy() -> None:
    assert evaluate(_state(), _Config()) == []


def test_lost_link_is_an_alarm() -> None:
    state = _state()
    state.connected = False
    alarms = evaluate(state, _Config())
    assert [a.key for a in alarms] == ["link"]


def test_stale_feed_is_an_alarm() -> None:
    state = _state()
    state.last_update["cogTrue"] = time.time() - 60.0
    assert [a.key for a in evaluate(state, _Config())] == ["stale"]


def test_shallow_depth_is_an_alarm_and_deep_is_not() -> None:
    shallow = _state()
    shallow.values["depth"] = 1.2
    assert [a.key for a in evaluate(shallow, _Config())] == ["depth"]
    deep = _state()
    deep.values["depth"] = 9.0
    assert evaluate(deep, _Config()) == []


def test_replay_does_not_cry_about_a_lost_link() -> None:
    state = _state()
    state.connected = False
    state.replay_active = True
    assert evaluate(state, _Config()) == []


def test_banner_names_one_alarm_or_counts_them() -> None:
    assert banner([]) == ""
    state = _state()
    state.connected = False
    state.values["depth"] = 0.5
    alarms = evaluate(state, _Config())
    assert banner(alarms) == "2 alarms"
