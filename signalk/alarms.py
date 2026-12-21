"""The conditions that deserve a shout on the status bar."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from signalk.models import State, signal_age

STALE_FEED_S = 20.0


@dataclass(frozen=True)
class Alarm:
    key: str
    message: str
    tone: str = "alarm"


def evaluate(state: State, config: Any, now: float | None = None) -> list[Alarm]:
    """Return the alarms that are active right now, in the order they matter."""
    now = now if now is not None else time.time()
    alarms: list[Alarm] = []
    if not state.connected and not getattr(state, "replay_active", False):
        alarms.append(Alarm("link", "Signal K link lost"))
    if state.connected:
        feed_age = signal_age(state, "cogTrue", now)
        if feed_age is not None and feed_age > STALE_FEED_S:
            alarms.append(Alarm("stale", "Position feed is stale"))
    depth = state.values.get("depth")
    limit = getattr(config, "depth_alarm_m", None)
    if depth is not None and limit is not None and depth < limit:
        alarms.append(Alarm("depth", f"Shallow water {depth:.1f} m"))
    return alarms


def banner(alarms: list[Alarm]) -> str:
    if not alarms:
        return ""
    if len(alarms) == 1:
        return alarms[0].message
    return f"{len(alarms)} alarms"
