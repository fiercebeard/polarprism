"""Base class for screens and the shape of the data a screen reads."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from kivy.clock import Clock
from kivy.uix.widget import Widget

from ui.tokens import Scale


class Page(Widget):
    """A screen. It places its children whenever its own size changes."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.scale = Scale.for_window(800.0, 480.0)
        self._relayout = Clock.create_trigger(self._do_relayout, -1)
        self.bind(size=self._queue, pos=self._queue)

    def _queue(self, *_args: Any) -> None:
        self._relayout()

    def _do_relayout(self, *_args: Any) -> None:
        self.relayout()
        for child in self.walk():
            invalidate = getattr(child, "invalidate", None)
            if callable(invalidate):
                invalidate()

    def relayout(self) -> None:
        raise NotImplementedError

    def refresh(self, data: Any, dt: float) -> None:
        raise NotImplementedError


@runtime_checkable
class SailData(Protocol):
    heading: float | None
    cog: float | None
    twa: float | None
    awa: float | None
    tws: float | None
    bsp: float | None
    bsp_target: float | None
    twa_target: float | None
    perf: float | None
    aws: float | None
    vmg: float | None
    vmc: float | None
    next_tack: float | None
    waypoint_bearing: float | None
    shift_range: tuple[float, float] | None
    bsp_trend: tuple[float, ...]
    tws_trend: tuple[float, ...]
    advice: str
    advice_detail: str
    advice_tone: str
    stale: frozenset[str]
