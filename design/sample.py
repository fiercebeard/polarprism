"""Sailing data read from a recorded log, for use while designing screens."""

from __future__ import annotations

import glob
import json
import math
import os


class Sample:
    """One moment of sailing, in the shape a screen reads."""

    def __init__(
        self,
        heading: float | None = None,
        cog: float | None = None,
        twa: float | None = None,
        awa: float | None = None,
        aws: float | None = None,
        tws: float | None = None,
        bsp: float | None = None,
        bsp_target: float | None = None,
        twa_target: float | None = None,
        perf: float | None = None,
        vmg: float | None = None,
        vmc: float | None = None,
        next_tack: float | None = None,
        waypoint_bearing: float | None = None,
        shift_range: tuple[float, float] | None = None,
        bsp_trend: tuple[float, ...] = (),
        tws_trend: tuple[float, ...] = (),
        advice: str = "",
        advice_detail: str = "",
        advice_tone: str = "normal",
        stale: frozenset[str] = frozenset(),
    ) -> None:
        self.heading = heading
        self.cog = cog
        self.twa = twa
        self.awa = awa
        self.aws = aws
        self.tws = tws
        self.bsp = bsp
        self.bsp_target = bsp_target
        self.twa_target = twa_target
        self.perf = perf
        self.vmg = vmg
        self.vmc = vmc
        self.next_tack = next_tack
        self.waypoint_bearing = waypoint_bearing
        self.shift_range = shift_range
        self.bsp_trend = bsp_trend
        self.tws_trend = tws_trend
        self.advice = advice
        self.advice_detail = advice_detail
        self.advice_tone = advice_tone
        self.stale = stale


def default_log() -> str | None:
    logs = sorted(glob.glob(os.path.join("sailing_logs", "*.jsonl")))
    return logs[-1] if logs else None


def load_records(path: str) -> list[dict]:
    records: list[dict] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def make_sample(records: list[dict], index: int) -> Sample:
    rec = records[index]
    twa = float(rec.get("twa", 0.0))
    heading = float(rec.get("headingTrue", 0.0))
    target = rec.get("polar_target_speed")
    perf = rec.get("polar_performance_pct")
    window = records[max(0, index - 300) : index + 1]
    twds = [float(r["twd"]) for r in window if "twd" in r]
    lo, hi = min(twds), max(twds)
    mid = float(rec.get("twd", 0.0))
    for edge in (lo, hi):
        if abs((edge - mid + 180.0) % 360.0 - 180.0) > 90.0:
            lo, hi = (lo + 360.0 if lo < mid else lo, hi - 360.0 if hi > mid + 180.0 else hi)
    bsp = float(rec.get("stw", 0.0))
    vmg = bsp * math.cos(math.radians(twa))
    other = (heading + 2 * twa) % 360.0
    side = "starboard" if twa >= 0.0 else "port"
    return Sample(
        heading=heading,
        cog=float(rec.get("cogTrue", heading)),
        twa=twa,
        awa=float(rec.get("awa", 0.0)) * (1.0 if twa >= 0.0 else -1.0),
        aws=float(rec.get("aws", 0.0)),
        tws=float(rec.get("tws", 0.0)),
        bsp=bsp,
        bsp_target=float(target) if target is not None else None,
        twa_target=42.0 if abs(twa) < 100.0 else 140.0,
        perf=float(perf) if perf is not None else None,
        vmg=vmg,
        vmc=vmg,
        next_tack=other,
        shift_range=(lo, hi),
        bsp_trend=tuple(float(r.get("stw", 0.0)) for r in records[max(0, index - 40) : index + 1]),
        tws_trend=tuple(float(r.get("tws", 0.0)) for r in records[max(0, index - 40) : index + 1]),
        advice=f"Hold on {side}",
        advice_detail=f"Opposite tack {other:03.0f}\u00b0 \u00b7 target {float(target):.1f} kts"
        if target is not None
        else f"Opposite tack {other:03.0f}\u00b0",
        advice_tone="good",
    )
