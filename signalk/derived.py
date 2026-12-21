"""One snapshot per frame of everything a screen shows, built from the live state.

Values use the units a sailor reads: knots and degrees true. Angles relative
to the bow are signed, and positive is starboard. The logs keep raw values;
only what is shown is damped.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Any

from boatpolars.parser import calc_vmc, calc_vmg, compute_true_wind, lookup_speed
from signalk.models import (
    MS_TO_KNOTS,
    State,
    derive_true_heading,
    signal_age,
    waypoint_bearing_rad,
)

STALE_AFTER_S = 6.0
TREND_SECONDS = 60.0
SHIFT_SECONDS = 300.0
ADVICE_INTERVAL_S = 1.0
MAX_DAMPING_LEVEL = 9


def wrap360(deg: float) -> float:
    return deg % 360.0


def signed_deg(deg: float) -> float:
    """Fold an angle into -180..180."""
    return (deg + 180.0) % 360.0 - 180.0


@dataclass(frozen=True)
class Derived:
    heading: float | None = None
    cog: float | None = None
    twa: float | None = None
    awa: float | None = None
    aws: float | None = None
    tws: float | None = None
    twd: float | None = None
    bsp: float | None = None
    bsp_target: float | None = None
    twa_target: float | None = None
    perf: float | None = None
    vmg: float | None = None
    vmc: float | None = None
    sog: float | None = None
    next_tack: float | None = None
    waypoint_bearing: float | None = None
    shift_range: tuple[float, float] | None = None
    bsp_trend: tuple[float, ...] = ()
    tws_trend: tuple[float, ...] = ()
    advice: str = ""
    advice_detail: str = ""
    advice_tone: str = "normal"
    stale: frozenset[str] = frozenset()
    position: tuple[float, float] | None = None
    track: tuple[tuple[float, float], ...] = ()
    now: float = 0.0
    twd_series: tuple[tuple[float, float], ...] = ()
    tws_series: tuple[tuple[float, float], ...] = ()
    bsp_series: tuple[tuple[float, float], ...] = ()
    sog_series: tuple[tuple[float, float], ...] = ()
    hdg_series: tuple[tuple[float, float], ...] = ()
    cog_series: tuple[tuple[float, float], ...] = ()
    twa_series: tuple[tuple[float, float], ...] = ()
    awa_series: tuple[tuple[float, float], ...] = ()
    perf_series: tuple[tuple[float, float], ...] = ()


Series = deque[tuple[float, float]]


class History:
    """What the wind and the boat have done, one entry per frame, per value."""

    def __init__(self, maxlen: int = 12000) -> None:
        self._series: dict[str, Series] = {
            name: deque(maxlen=maxlen) for name in ("twd", "tws", "bsp")
        }
        self._pos: deque[tuple[float, float, float]] = deque(maxlen=7200)
        self._pos_at = -1.0e9
        self._slow: dict[str, deque[tuple[float, float]]] = {
            name: deque(maxlen=maxlen)
            for name in ("twd", "tws", "bsp", "sog", "hdg", "cog", "twa", "awa", "perf")
        }
        self._slow_at: dict[str, float] = {name: -1.0e9 for name in self._slow}

    def add_slow(self, now: float, values: dict[str, float | None]) -> None:
        """One value per second for the slow history the wind screen plots."""
        for name, value in values.items():
            if value is None or now - self._slow_at[name] < 1.0:
                continue
            self._slow_at[name] = now
            self._slow[name].append((now, float(value)))

    def series(self, name: str) -> tuple[tuple[float, float], ...]:
        return tuple(self._slow[name])

    def add_position(self, now: float, lat: float, lon: float) -> None:
        """One position per second at most, so a track stays light however fast frames run."""
        if now - self._pos_at < 1.0:
            return
        self._pos_at = now
        self._pos.append((now, lat, lon))

    def track(self) -> tuple[tuple[float, float], ...]:
        return tuple((lat, lon) for _, lat, lon in self._pos)

    def add(self, now: float, twd: float | None, tws: float | None, bsp: float | None) -> None:
        for name, value in (("twd", twd), ("tws", tws), ("bsp", bsp)):
            if value is not None:
                self._series[name].append((now, value))

    def _recent(self, name: str, now: float, seconds: float) -> list[float]:
        return [value for at, value in self._series[name] if now - at <= seconds]

    def trend(self, now: float, name: str, points: int = 48) -> tuple[float, ...]:
        values = self._recent(name, now, TREND_SECONDS)
        if len(values) <= points:
            return tuple(values)
        step = (len(values) - 1) / (points - 1)
        return tuple(values[round(i * step)] for i in range(points))

    def wind_shift(self, now: float) -> tuple[float, float] | None:
        """The band the true wind direction has moved through over the last few minutes.

        The band is at most 180 degrees wide, so it always shows the range
        around the wind the boat actually has, never the long way round.
        """
        twd = self._series["twd"]
        if not twd:
            return None
        latest = twd[-1][1]
        offsets = [signed_deg(value - latest) for at, value in twd if now - at <= SHIFT_SECONDS]
        if not offsets:
            return None
        lo, hi = min(offsets), max(offsets)
        if hi - lo < 1.0:
            return None
        return (wrap360(latest + lo), wrap360(latest + hi))


class Smoother:
    """Display damping. Each shown value eases towards its raw value."""

    def __init__(self, tau: float) -> None:
        self.tau = tau
        self._values: dict[str, float] = {}

    def update(
        self, name: str, value: float | None, dt: float, wraps: bool = False
    ) -> float | None:
        if value is None:
            self._values.pop(name, None)
            return None
        current = self._values.get(name)
        if current is None or self.tau <= 0.0 or dt <= 0.0:
            self._values[name] = value
            return value
        delta = signed_deg(value - current) if wraps else value - current
        new = current + delta * (1.0 - math.exp(-dt / self.tau))
        self._values[name] = wrap360(new) if wraps and name in ("heading", "cog", "twd") else new
        return self._values[name]

    def reset(self) -> None:
        self._values.clear()


def damping_tau(level: int) -> float:
    """Seconds a value takes to settle. Level 0 is no damping; level 9 is 2.7 s."""
    level = max(0, min(MAX_DAMPING_LEVEL, level))
    return level * 0.3


def recommend(
    twa_deg: float,
    tws_kts: float,
    heading_deg: float | None,
    waypoint_bearing_deg: float | None,
    polar: Any,
) -> tuple[str, str, str]:
    """One sentence for the crew: what to do, why, and how urgent it is.

    Tones are ``good`` (keep doing this), ``normal`` (a small correction) and
    ``warn`` (change tack).
    """
    twd = wrap360(heading_deg + twa_deg) if heading_deg is not None else None
    vmc_data = None
    if polar is not None and waypoint_bearing_deg is not None and twd is not None:
        vmc_data = calc_vmc(polar, tws_kts, signed_deg(waypoint_bearing_deg - twd))

    if vmc_data is not None and heading_deg is not None and twd is not None:
        best_twa = float(vmc_data["best_twa"])
        best_tack = "starboard" if best_twa >= 0.0 else "port"
        if best_tack != ("starboard" if twa_deg >= 0.0 else "port"):
            action = "Tack" if abs(best_twa) < 90.0 else "Gybe"
            course = wrap360(twd + best_twa)
            return (
                f"{action} and sail {course:.0f}\u00b0",
                f"VMC {vmc_data['best_vmc']:.1f} kts",
                "warn",
            )
        course = wrap360(twd + best_twa)
        diff = signed_deg(course - heading_deg)
        if abs(diff) < 5.0:
            return (f"Hold {course:.0f}\u00b0", f"VMC {vmc_data['best_vmc']:.1f} kts", "good")
        if diff > 0.0:
            return (
                f"Head up {diff:.0f}\u00b0 to {course:.0f}\u00b0",
                f"VMC {vmc_data['best_vmc']:.1f} kts",
                "normal",
            )
        return (
            f"Bear away {-diff:.0f}\u00b0 to {course:.0f}\u00b0",
            f"VMC {vmc_data['best_vmc']:.1f} kts",
            "normal",
        )

    vmg_data = calc_vmg(polar, tws_kts) if polar is not None else None
    if vmg_data is not None and vmc_data is None:
        abs_twa = abs(twa_deg)
        upwind = abs_twa < 90.0
        key = "upwind_twa" if upwind else "downwind_twa"
        if key in vmg_data:
            target = float(vmg_data[key])
            diff = abs_twa - target
            reach = "upwind" if upwind else "downwind"
            if diff > 10.0:
                return (
                    f"Head up {diff:.0f}\u00b0",
                    f"Best VMG at {target:.0f}\u00b0, {vmg_data[f'{reach}_vmg']:.1f} kts",
                    "normal",
                )
            if diff < -10.0:
                return (
                    f"Bear away {-diff:.0f}\u00b0",
                    f"Best VMG at {target:.0f}\u00b0, {vmg_data[f'{reach}_vmg']:.1f} kts",
                    "normal",
                )
            return (f"On a good {reach} angle", f"VMG {vmg_data[f'{reach}_vmg']:.1f} kts", "good")
        return ("Sail on", "", "normal")
    return ("", "", "normal")


class Deriver:
    """Builds the snapshot for one frame and remembers what earlier frames showed."""

    def __init__(self, damping_level: int = 3, stale_after: float = STALE_AFTER_S) -> None:
        self.history = History()
        self.smoother = Smoother(damping_tau(damping_level))
        self.stale_after = stale_after
        self._advice_at = -1.0e9
        self._advice: tuple[str, str, str] = ("", "", "normal")

    def set_damping(self, level: int) -> None:
        self.smoother.tau = damping_tau(level)

    def _live(self, state: State, key: str, now: float) -> tuple[Any, bool]:
        """A raw value, and whether it is too old to trust."""
        age = signal_age(state, key, now)
        stale = age is not None and age > self.stale_after
        return state.values.get(key), stale

    def snapshot(self, state: State, now: float, dt: float) -> Derived:
        heading_rad, heading_stale = self._live(state, "headingTrue", now)
        if heading_rad is None:
            heading_rad, heading_stale = self._live(state, "headingMagnetic", now)
        cog_rad, cog_stale = self._live(state, "cogTrue", now)
        awa_rad, awa_stale = self._live(state, "windAngleApparent", now)
        aws_ms, aws_stale = self._live(state, "windSpeedApparent", now)
        stw_ms, bsp_stale = self._live(state, "speedThroughWater", now)
        sog_ms, _ = self._live(state, "speedOverGround", now)

        heading_rad = derive_true_heading(state) if heading_rad is not None else None
        twa_rad, tws_ms = compute_true_wind(awa_rad, aws_ms, stw_ms)
        wind_stale = awa_stale or aws_stale or bsp_stale
        if twa_rad is None:
            twa_rad, twa_stale = self._live(state, "windAngleTrue", now)
            tws_ms, tws_stale = self._live(state, "windSpeedTrue", now)
            wind_stale = bool(twa_stale or tws_stale)
        twa_deg = signed_deg(math.degrees(twa_rad)) if twa_rad is not None else None
        tws = tws_ms * MS_TO_KNOTS if tws_ms is not None else None

        smooth = self.smoother
        heading = smooth.update(
            "heading", math.degrees(heading_rad) if heading_rad is not None else None, dt, True
        )
        cog = smooth.update("cog", math.degrees(cog_rad) if cog_rad is not None else None, dt, True)
        twa = smooth.update("twa", twa_deg, dt)
        awa = smooth.update("awa", math.degrees(awa_rad) if awa_rad is not None else None, dt)
        aws = smooth.update("aws", aws_ms * MS_TO_KNOTS if aws_ms is not None else None, dt)
        tws = smooth.update("tws", tws, dt)
        bsp = smooth.update("bsp", stw_ms * MS_TO_KNOTS if stw_ms is not None else None, dt)
        twd = wrap360(heading + twa) if heading is not None and twa is not None else None

        polar = state.polar_data.get(state.polar_active) if state.polar_active else None
        bsp_target: float | None = None
        twa_target: float | None = None
        perf: float | None = None
        vmg = bsp * math.cos(math.radians(twa)) if bsp is not None and twa is not None else None
        if polar is not None and twa is not None and tws is not None:
            bsp_target = lookup_speed(polar, abs(twa), tws)
            vmg_data = calc_vmg(polar, tws)
            key = "upwind_twa" if abs(twa) < 90.0 else "downwind_twa"
            if vmg_data is not None and key in vmg_data:
                twa_target = float(vmg_data[key]) * (1.0 if twa >= 0.0 else -1.0)
            if bsp_target is not None and bsp_target > 0.0 and bsp is not None:
                perf = bsp / bsp_target * 100.0

        waypoint_rad = waypoint_bearing_rad(state)
        waypoint_deg = math.degrees(waypoint_rad) if waypoint_rad is not None else None
        vmc: float | None = None
        if waypoint_deg is not None and twd is not None and twa is not None and bsp is not None:
            vmc = bsp * math.cos(math.radians(signed_deg(twa - signed_deg(waypoint_deg - twd))))
        if now - self._advice_at >= ADVICE_INTERVAL_S:
            self._advice_at = now
            self._advice = (
                ("", "", "normal")
                if twa is None or tws is None
                else recommend(twa, tws, heading, waypoint_deg, polar)
            )

        self.history.add(now, twd, tws, bsp)
        self.history.add_slow(
            now,
            {
                "twd": twd,
                "tws": tws,
                "bsp": bsp,
                "sog": sog_ms * MS_TO_KNOTS if sog_ms is not None else None,
                "hdg": heading,
                "cog": cog,
                "twa": twa,
                "awa": awa,
                "perf": perf,
            },
        )
        lat = state.position.get("lat")
        lon = state.position.get("lon")
        position: tuple[float, float] | None = None
        if lat is not None and lon is not None:
            position = (float(lat), float(lon))
            self.history.add_position(now, position[0], position[1])
        stale = set()
        if heading_stale and heading is not None:
            stale.add("heading")
        if cog_stale:
            stale.add("cog")
        if wind_stale:
            stale.update(("twa", "tws"))
        if awa_stale or aws_stale:
            stale.add("awa")
            stale.add("aws")
        if bsp_stale:
            stale.add("bsp")

        return Derived(
            heading=heading,
            cog=cog,
            twa=twa,
            awa=awa,
            aws=aws,
            tws=tws,
            twd=twd,
            bsp=bsp,
            bsp_target=bsp_target,
            twa_target=twa_target,
            perf=perf,
            vmg=vmg,
            vmc=vmc,
            sog=sog_ms * MS_TO_KNOTS if sog_ms is not None else None,
            next_tack=wrap360(heading + 2.0 * twa)
            if heading is not None and twa is not None
            else None,
            waypoint_bearing=waypoint_deg,
            shift_range=self.history.wind_shift(now),
            bsp_trend=self.history.trend(now, "bsp"),
            tws_trend=self.history.trend(now, "tws"),
            advice=self._advice[0],
            advice_detail=self._advice[1],
            advice_tone=self._advice[2],
            stale=frozenset(stale),
            position=position,
            track=self.history.track(),
            now=now,
            twd_series=self.history.series("twd"),
            tws_series=self.history.series("tws"),
            bsp_series=self.history.series("bsp"),
            sog_series=self.history.series("sog"),
            hdg_series=self.history.series("hdg"),
            cog_series=self.history.series("cog"),
            twa_series=self.history.series("twa"),
            awa_series=self.history.series("awa"),
            perf_series=self.history.series("perf"),
        )
