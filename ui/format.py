"""Ways of turning instrument values into the short strings shown on screen."""

from __future__ import annotations

from collections.abc import Sequence


def num(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "---"
    return f"{value:.{digits}f}"


def bearing(value: float | None, suffix: str = "\u00b0") -> str:
    if value is None:
        return f"---{suffix}"
    return f"{round(value) % 360:03d}{suffix}"


def side(twa: float | None) -> str | None:
    """A wind angle carries its side in words, never in a sign or a colour."""
    if twa is None:
        return None
    return "S" if twa >= 0.0 else "P"


def wind_angle(twa: float | None) -> str:
    if twa is None:
        return "---"
    return f"{abs(twa):.0f} {side(twa)}"


def signed(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "---"
    return f"{value:+.{digits}f}"


def delta_word(value: float | None, digits: int = 1) -> str:
    """A target difference with a word instead of a plus or minus sign."""
    if value is None:
        return ""
    mag = abs(value)
    if mag < 10.0 ** (-digits) / 2.0:
        return "on target"
    return f"{mag:.{digits}f} {'over' if value > 0 else 'under'}"


def percent(value: float | None) -> str:
    if value is None:
        return "---"
    return f"{value:.0f}%"


def downsample(values: Sequence[float], points: int) -> list[float]:
    if points <= 0 or not values:
        return []
    if len(values) <= points:
        return list(values)
    last = len(values) - 1
    return [values[round(i * last / (points - 1))] for i in range(points)]
