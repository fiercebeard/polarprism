"""Base classes for widgets that paint themselves on a canvas."""

from __future__ import annotations

import logging
import math
from typing import Any

from kivy.clock import Clock
from kivy.uix.widget import Widget

from ui.theme import THEME
from ui.tokens import MOTION

_logger = logging.getLogger("polarprism")


def approach(current: float, target: float, dt: float, tau: float, wrap: bool = False) -> float:
    """Move ``current`` a step towards ``target`` so that changes glide instead of jumping."""
    delta = (target - current + 180.0) % 360.0 - 180.0 if wrap else target - current
    step = 1.0 - math.exp(-dt / tau) if dt > 0.0 and tau > 0.0 else 1.0
    return current + delta * step


def glide(
    shown: dict[str, float],
    seen: set[str],
    owner: Any,
    names: tuple[str, ...],
    wraps: tuple[str, ...],
    dt: float,
) -> bool:
    """Move every animated value on ``owner`` one step towards its target. Returns whether any moved."""
    changed = False
    for name in names:
        target = getattr(owner, name)
        if target is None:
            continue
        current = shown[name]
        if name not in seen:
            seen.add(name)
            shown[name] = float(target)
            changed = True
            continue
        new = approach(current, float(target), dt, MOTION["needle"], wrap=name in wraps)
        if abs(new - current) > 1e-4:
            shown[name] = new
            changed = True
    return changed


def is_scroll(touch: Any) -> bool:
    """True for the touch events a mouse wheel generates, which are never taps."""
    return bool(getattr(touch, "is_mouse_scrolling", False))


class Painted(Widget):
    """A widget that redraws itself only when something it shows has changed."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._drawn: tuple | None = None
        self._trigger = Clock.create_trigger(self._redraw, -1)
        self.bind(pos=self._changed, size=self._changed)

    def invalidate(self) -> None:
        self._trigger()

    def _changed(self, *_args: Any) -> None:
        self._trigger()

    def state(self) -> tuple:
        """Values that change what this widget draws."""
        return ()

    def _origin(self) -> tuple[float, float]:
        """This widget's bottom-left corner in window coordinates, by adding up its
        parents' positions. Kivy draws in window coordinates and does not do this for us."""
        x, y = self.x, self.y
        parent = self.parent
        while parent is not None and hasattr(parent, "x"):
            x += parent.x
            y += parent.y
            parent = parent.parent
        return (float(x), float(y))

    @property
    def ax(self) -> float:
        return self._origin()[0]

    @property
    def ay(self) -> float:
        return self._origin()[1]

    @property
    def acenter(self) -> tuple[float, float]:
        ox, oy = self._origin()
        return (ox + self.width / 2, oy + self.height / 2)

    def _redraw(self, *_args: Any) -> None:
        key = (
            round(self.ax),
            round(self.ay),
            round(self.width),
            round(self.height),
            THEME.generation,
            self.state(),
        )
        if key == self._drawn:
            return
        self._drawn = key
        self.canvas.clear()
        try:
            with self.canvas:
                self.draw()
        except Exception:
            _logger.exception("%s could not draw itself", type(self).__name__)
            self.canvas.clear()

    def draw(self) -> None:
        raise NotImplementedError
