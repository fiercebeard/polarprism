"""The frame around every screen: the rail, the status bar and the replay strip."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ui.draw import fit_size, panel, text, text_width
from ui.theme import THEME
from ui.tokens import RADIUS
from ui.widgets.base import Painted, is_scroll

Region = tuple[float, float, float, float]
Action = Callable[[], None]


def _noop() -> None:
    pass


class Regions(Painted):
    """A control made of several tap areas that are placed when it is drawn."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._regions: dict[str, Region] = {}
        self._actions: dict[str, Action] = {}
        self._pressed: str | None = None

    def _region_at(self, x: float, y: float) -> str | None:
        for name, (rx, ry, rw, rh) in self._regions.items():
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                return name
        return None

    def _draw_region(
        self,
        name: str,
        pos: tuple[float, float],
        size: tuple[float, float],
        label: str,
        on: bool,
        hot: bool,
    ) -> None:
        self._regions[name] = (pos[0], pos[1], size[0], size[1])
        pal = THEME.palette
        if on:
            fill: tuple[float, float, float, float] | None = (
                pal.accent[0],
                pal.accent[1],
                pal.accent[2],
                0.22,
            )
            border, color = pal.accent, pal.text
        elif hot:
            fill, border, color = (
                (pal.text[0], pal.text[1], pal.text[2], 0.17),
                pal.panel_border,
                pal.text,
            )
        else:
            fill, border, color = pal.panel, pal.panel_border, pal.muted
        panel(pos, size, RADIUS * 0.55, fill, border, 1.5 if on else 1.0, pal.shadow)
        inset = min(size) * 0.12
        size_px = fit_size(label, size[1] * 0.42, size[0] - 2 * inset, bold=on)
        text(label, pos[0] + size[0] / 2, pos[1] + size[1] / 2, size_px, color, bold=on)

    def on_touch_down(self, touch: Any) -> bool:
        if super().on_touch_down(touch):
            return True
        if is_scroll(touch) or not self.collide_point(*touch.pos):
            return False
        name = self._region_at(*touch.pos)
        if name is None:
            return False
        touch.grab(self)
        self._pressed = name
        self.invalidate()
        return True

    def on_touch_up(self, touch: Any) -> bool:
        if touch.grab_current is self:
            touch.ungrab(self)
            name = self._pressed
            self._pressed = None
            if name is not None and self._region_at(*touch.pos) == name:
                self._actions.get(name, _noop)()
            self.invalidate()
            return True
        return bool(super().on_touch_up(touch))


class Rail(Regions):
    """The screens, always within reach of a thumb on the left."""

    def __init__(
        self, items: tuple[tuple[str, str], ...] = (), active: str | None = None, **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.items = items
        self.active = active
        self.on_select: Callable[[str], None] | None = None
        self._actions = {key: self._make_select(key) for key, _ in items}

    def _make_select(self, key: str) -> Action:
        def select() -> None:
            if self.on_select is not None:
                self.on_select(key)

        return select

    def state(self) -> tuple:
        return (self.items, self.active, self._pressed)

    def draw(self) -> None:
        w, h = self.width, self.height
        if not self.items or w < 8.0 or h < 8.0:
            return
        n = len(self.items)
        gap = max(4.0, h * 0.012)
        btn_h = min((h - (n + 1) * gap) / n, h * 0.2)
        btn_w = w - gap * 2
        block = n * btn_h + (n - 1) * gap
        y0 = self.ay + (h - block) / 2
        self._regions = {}
        for i, (key, label) in enumerate(self.items):
            y = y0 + (n - 1 - i) * (btn_h + gap)
            self._draw_region(
                key,
                (self.ax + gap, y),
                (btn_w, btn_h),
                label,
                key == self.active,
                self._pressed == key,
            )


class StatusBar(Regions):
    """Link, position fix, time, palette and alarms, in one thin strip."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.link_ok: bool | None = None
        self.gps: bool | None = None
        self.clock = ""
        self.replay = ""
        self.alarm: str | None = None
        self.palette_label = ""
        self.on_palette: Action | None = None
        self._actions = {"palette": self._fire_palette}

    def _fire_palette(self) -> None:
        if self.on_palette is not None:
            self.on_palette()

    def state(self) -> tuple:
        return (
            self.link_ok,
            self.gps,
            self.clock,
            self.replay,
            self.alarm,
            self.palette_label,
            self._pressed,
        )

    def _lamp(self, x: float, cy: float, h: float, state: bool | None, label: str) -> float:
        pal = THEME.palette
        color = pal.good if state else pal.alarm if state is False else pal.dim
        dot = h * 0.20
        panel((x, cy - dot / 2), (dot, dot), dot / 2, color, None, 0.0, None)
        size = h * 0.42
        tw, _ = text(label, x + dot * 1.6, cy, size, pal.muted, halign="left")
        return dot * 1.6 + tw

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 40.0 or h < 12.0:
            return
        pal = THEME.palette
        panel((self.ax, self.ay), (w, h), RADIUS * 0.5, pal.panel, pal.panel_border, 1.0, None)
        self._regions = {}
        cy = self.ay + h / 2
        pad = h * 0.6
        size = h * 0.42
        x = self.ax + pad
        x += self._lamp(x, cy, h, self.link_ok, "Signal K") + pad
        x += self._lamp(x, cy, h, self.gps, "GPS") + pad

        if self.clock:
            text(self.clock, self.ax + w / 2, cy, h * 0.56, pal.text, bold=True)

        right = self.ax + w - pad
        for value, color in ((self.alarm, pal.alarm), (self.replay, pal.warn)):
            if value:
                tw, _ = text(value, right, cy, size, color, bold=True, halign="right")
                right -= tw + pad

        chip_h = h * 0.70
        chip_w = max(h * 1.6, text_width(self.palette_label, size) * 2.0)
        self._draw_region(
            "palette",
            (right - chip_w, cy - chip_h / 2),
            (chip_w, chip_h),
            self.palette_label,
            False,
            self._pressed == "palette",
        )


class ReplayStrip(Regions):
    """Transport controls for a replayed sailing log."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.label = ""
        self.progress = 0.0
        self.playing = False
        self.on_toggle: Action | None = None
        self.on_stop: Action | None = None
        self._actions = {"toggle": self._fire_toggle, "stop": self._fire_stop}

    def _fire_toggle(self) -> None:
        if self.on_toggle is not None:
            self.on_toggle()

    def _fire_stop(self) -> None:
        if self.on_stop is not None:
            self.on_stop()

    def state(self) -> tuple:
        return (self.label, round(self.progress, 4), self.playing, self._pressed)

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 40.0 or h < 12.0:
            return
        pal = THEME.palette
        self._regions = {}
        gap = h * 0.12
        bw = min(h * 2.4, w * 0.12)
        bh = h - 2 * gap
        self._draw_region(
            "stop", (self.ax + gap, self.ay + gap), (bw, bh), "Stop", False, self._pressed == "stop"
        )
        self._draw_region(
            "toggle",
            (self.ax + gap * 2 + bw, self.ay + gap),
            (bw, bh),
            "Pause" if self.playing else "Play",
            False,
            self._pressed == "toggle",
        )
        bar_w = w * 0.26
        bx = self.ax + w - gap - bar_w
        label_x = self.ax + gap * 3 + bw * 2
        label_size = fit_size(self.label, h * 0.42, bx - gap - label_x)
        text(self.label, label_x, self.ay + h / 2, label_size, pal.text, halign="left")
        bar_h = h * 0.14
        panel(
            (bx, self.ay + h / 2 - bar_h / 2),
            (bar_w, bar_h),
            bar_h * 0.5,
            pal.panel_border,
            None,
            0.0,
            None,
        )
        fill_w = max(bar_h, bar_w * max(0.0, min(1.0, self.progress)))
        panel(
            (bx, self.ay + h / 2 - bar_h / 2),
            (fill_w, bar_h),
            bar_h * 0.5,
            pal.accent,
            None,
            0.0,
            None,
        )
