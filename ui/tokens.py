"""Design values shared by every screen: scale, type sizes, spacing and motion."""

from __future__ import annotations

from dataclasses import dataclass

BASE_W = 800.0
BASE_H = 480.0
MIN_TARGET = 56.0
MIN_TARGET_FLOOR = 44.0
MAX_SCALE = 3.0
MIN_SCALE = 0.5
RADIUS = 14.0
LINE = 1.5

TYPE_SIZES = {
    "title": 18.0,
    "value": 30.0,
    "button": 17.0,
    "label": 13.0,
    "caption": 11.0,
}

MOTION = {
    "needle": 0.35,
    "page": 0.22,
    "press": 0.18,
    "pulse": 1.2,
}

EASE = "out_cubic"


@dataclass(frozen=True)
class Scale:
    """Pixel sizes derived from one window size.

    The reference window is 800x480. On a larger window everything grows in
    proportion to the smaller of the two ratios, so a layout never overflows.
    """

    factor: float
    font_scale: float = 1.0

    @classmethod
    def for_window(cls, width: float, height: float, font_scale: float = 1.0) -> Scale:
        factor = min(width / BASE_W, height / BASE_H)
        factor = max(MIN_SCALE, min(factor, MAX_SCALE))
        return cls(factor, max(0.7, min(font_scale, 1.6)))

    def u(self, base: float) -> float:
        return base * self.factor

    @property
    def target(self) -> float:
        """Smallest size a control may have and still take a wet finger."""
        return max(self.u(MIN_TARGET), MIN_TARGET_FLOOR)

    def font(self, role: str) -> float:
        return max(9.0, TYPE_SIZES[role] * self.factor * self.font_scale)

    @property
    def line(self) -> float:
        return max(1.0, 1.5 * self.factor)
