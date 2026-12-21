"""Controls built for a wet finger: every one is at least the minimum target size."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from kivy.clock import Clock

from ui.draw import fit_size, line, panel, text
from ui.palette import Color
from ui.theme import THEME
from ui.tokens import MOTION, RADIUS
from ui.widgets.base import Painted, is_scroll


class BigButton(Painted):
    def __init__(
        self, label: str = "", on_release: Callable[[], None] | None = None, **kwargs: Any
    ) -> None:
        super().__init__(**kwargs)
        self.label = label
        self.on_release = on_release
        self.selected = False
        self.tone = "normal"
        self.hint: str | None = None
        self.show_hint = False
        self.marker = False
        self._pressed = False
        self._flash = 0.0

    def state(self) -> tuple:
        return (
            self.label,
            self.selected,
            self.tone,
            self._pressed,
            self._flash > 0.0,
            self.show_hint and self.hint,
            self.marker,
        )

    def press(self) -> None:
        """Activate the button from the keyboard, with the same feedback as a tap."""
        self._activate()

    def _activate(self) -> None:
        self._flash = 1.0
        self.invalidate()
        Clock.schedule_once(self._end_flash, MOTION["press"])
        if self.on_release is not None:
            self.on_release()

    def _end_flash(self, *_args: Any) -> None:
        self._flash = 0.0
        self.invalidate()

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 8.0 or h < 8.0:
            return
        pal = THEME.palette
        x, y = self.ax, self.ay
        pad = min(w, h) * 0.12
        hot = self._pressed or self._flash > 0.0
        if self.selected:
            fill: Color | None = (pal.accent[0], pal.accent[1], pal.accent[2], 0.22)
            border: Color = pal.accent
            color: Color = pal.text
        elif hot:
            fill, border, color = (
                (pal.text[0], pal.text[1], pal.text[2], 0.17),
                pal.panel_border,
                pal.text,
            )
        else:
            fill, border, color = pal.panel, pal.panel_border, pal.muted
        border_width = 1.5 if self.selected else 1.0
        if self.tone in ("warn", "alarm") and not self.selected:
            border = pal.warn if self.tone == "warn" else pal.alarm
        panel((x, y), (w, h), RADIUS * 0.55, fill, border, border_width, pal.shadow)
        if self.marker and self.selected:
            bar_h = h * 0.42
            panel(
                (x + pad * 0.35, y + h / 2 - bar_h / 2),
                (max(2.0, h * 0.035), bar_h),
                bar_h * 0.5,
                pal.accent,
                None,
                0.0,
                None,
            )
        size = fit_size(
            self.label,
            h * 0.42,
            w - 2 * pad - (pad if self.marker and self.selected else 0.0),
            bold=self.selected,
        )
        text(
            self.label,
            x + w / 2 + (pad * 0.25 if self.marker else 0.0),
            y + h / 2,
            size,
            color,
            bold=self.selected,
        )
        if self.show_hint and self.hint:
            text(
                self.hint,
                x + w - pad * 0.6,
                y + h - pad * 0.6,
                max(9.0, h * 0.22),
                pal.dim,
                halign="right",
                valign="top",
            )

    def on_touch_down(self, touch: Any) -> bool:
        if super().on_touch_down(touch):
            return True
        if is_scroll(touch) or not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self._pressed = True
        self.invalidate()
        return True

    def on_touch_up(self, touch: Any) -> bool:
        if touch.grab_current is self:
            touch.ungrab(self)
            self._pressed = False
            if self.collide_point(*touch.pos):
                self._activate()
            self.invalidate()
            return True
        return bool(super().on_touch_up(touch))


class Segmented(Painted):
    """One control with a row of options, where the whole segment is the target."""

    def __init__(
        self,
        options: tuple[str, ...] = (),
        index: int = 0,
        on_change: Callable[[int], None] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.options = options
        self.index = index
        self.on_change = on_change
        self._pressed = -1

    def state(self) -> tuple:
        return (self.options, self.index, self._pressed)

    def select(self, index: int) -> None:
        index = max(0, min(index, len(self.options) - 1))
        if index != self.index:
            self.index = index
            if self.on_change is not None:
                self.on_change(index)
        self.invalidate()

    def _segment_at(self, x: float) -> int:
        if not self.options:
            return -1
        return max(
            0, min(len(self.options) - 1, int((x - self.ax) / (self.width / len(self.options))))
        )

    def draw(self) -> None:
        if not self.options or self.width < 8.0 or self.height < 8.0:
            return
        pal = THEME.palette
        panel(
            (self.ax, self.ay),
            (self.width, self.height),
            RADIUS * 0.55,
            pal.panel,
            pal.panel_border,
            1.0,
            pal.shadow,
        )
        seg_w = self.width / len(self.options)
        pad = min(seg_w, self.height) * 0.12
        for i, label in enumerate(self.options):
            sx = self.ax + i * seg_w
            on = i == self.index
            if on or i == self._pressed:
                panel(
                    (sx + 2.0, self.ay + 2.0),
                    (seg_w - 4.0, self.height - 4.0),
                    RADIUS * 0.45,
                    (pal.accent[0], pal.accent[1], pal.accent[2], 0.24 if on else 0.12),
                    None,
                    0.0,
                    None,
                )
            if i > 0:
                line([sx, self.ay + pad, sx, self.ay + self.height - pad], 1.0, pal.panel_border)
            size = fit_size(label, self.height * 0.40, seg_w - 2 * pad, bold=on)
            text(
                label,
                sx + seg_w / 2,
                self.ay + self.height / 2,
                size,
                pal.text if on else pal.muted,
                bold=on,
            )

    def on_touch_down(self, touch: Any) -> bool:
        if super().on_touch_down(touch):
            return True
        if is_scroll(touch) or not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self._pressed = self._segment_at(touch.pos[0])
        self.invalidate()
        return True

    def on_touch_up(self, touch: Any) -> bool:
        if touch.grab_current is self:
            touch.ungrab(self)
            self._pressed = -1
            if self.collide_point(*touch.pos):
                self.select(self._segment_at(touch.pos[0]))
            self.invalidate()
            return True
        return bool(super().on_touch_up(touch))


class AdviceStrip(Painted):
    """One sentence telling the crew what to do, and why."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.headline = ""
        self.detail = ""
        self.tone = "normal"

    def state(self) -> tuple:
        return (self.headline, self.detail, self.tone)

    def draw(self) -> None:
        w, h = self.width, self.height
        if w < 16.0 or h < 12.0:
            return
        pal = THEME.palette
        pad = min(w, h) * 0.14
        tone = self.tone if self.tone in ("good", "warn", "alarm") else "normal"
        accent = {
            "good": pal.good,
            "warn": pal.warn,
            "alarm": pal.alarm,
            "normal": pal.accent,
        }[tone]
        panel(
            (self.ax, self.ay), (w, h), RADIUS * 0.6, pal.panel, pal.panel_border, 1.0, pal.shadow
        )
        bar_h = h - 2 * pad
        panel(
            (self.ax + pad * 0.6, self.ay + pad),
            (max(3.0, h * 0.045), bar_h),
            bar_h * 0.5,
            accent,
            None,
            0.0,
            None,
        )
        x = self.ax + pad * 2.2
        if self.headline:
            size = fit_size(self.headline, h * 0.46, w * 0.34, bold=True)
            tw, _ = text(self.headline, x, self.ay + h / 2, size, accent, bold=True, halign="left")
            x += tw + pad * 1.2
        if self.detail:
            avail = self.ax + w - pad - x
            if avail > h:
                size = fit_size(self.detail, h * 0.38, avail)
                text(self.detail, x, self.ay + h / 2, size, pal.text, halign="left")
