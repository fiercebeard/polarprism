"""The frame around every screen, and the slide from one screen to the next."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from kivy.animation import Animation

from ui.draw import text
from ui.pages.base import Page
from ui.theme import THEME
from ui.tokens import EASE, MOTION, Scale
from ui.widgets.backdrop import Backdrop
from ui.widgets.chrome import Rail, ReplayStrip, StatusBar


class PlaceholderPage(Page):
    """Shown for a screen that a later phase builds, so the rail always works."""

    def __init__(self, title: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.title = title
        self.bind(pos=self._draw, size=self._draw)
        self._drawn: tuple | None = None

    def _draw(self, *_args: Any) -> None:
        parent = self.parent
        cx, cy = float(self.center_x), float(self.center_y)
        while parent is not None and hasattr(parent, "x"):
            cx += parent.x
            cy += parent.y
            parent = parent.parent
        key = (round(cx), round(cy), round(self.width), round(self.height), THEME.generation)
        if key == self._drawn:
            return
        self._drawn = key
        self.canvas.clear()
        with self.canvas:
            pal = THEME.palette
            text(self.title, cx, cy + self.height * 0.06, self.height * 0.12, pal.text, bold=True)
            text(
                "This screen is built in a later phase.",
                cx,
                cy - self.height * 0.08,
                self.height * 0.05,
                pal.muted,
            )

    def relayout(self) -> None:
        self._draw()

    def refresh(self, data: Any, dt: float) -> None:
        return None


class Shell(Page):
    def __init__(self, pages: dict[str, Page], order: tuple[str, ...], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.pages = pages
        self.order = order
        self.backdrop = Backdrop()
        self.rail = Rail()
        self.status = StatusBar()
        self.replay_strip = ReplayStrip()
        self.current: str | None = None
        self.page: Page | None = None
        self._outgoing: Page | None = None
        self.on_select: Callable[[str], None] | None = None
        self.rail.items = tuple((key, key.capitalize()) for key in order)
        self.rail.on_select = self._select
        for child in (self.backdrop, self.rail, self.status, self.replay_strip):
            self.add_widget(child)
        self.replay_strip.size = (0.0, 0.0)
        self.replay_strip.pos = (-100.0, -100.0)

    def relayout(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        self.scale = Scale.for_window(w, h, THEME.font_scale)
        THEME.set_scale(w, h)
        gap = max(4.0, 8.0 * self.scale.factor)
        rail_w = max(self.scale.target, w * 0.085)
        status_h = max(self.scale.target * 0.62, h * 0.065, 30.0)
        self.backdrop.pos = (0.0, 0.0)
        self.backdrop.size = (w, h)
        self.rail.pos = (0.0, 0.0)
        self.rail.size = (rail_w, h)
        left = rail_w + gap
        right = w - gap
        self.status.pos = (left, h - gap - status_h)
        self.status.size = (right - left, status_h)
        bottom = gap
        if self.replay_strip.width > 0.0:
            replay_h = self.scale.target * 0.92
            self.replay_strip.pos = (left, bottom)
            self.replay_strip.size = (right - left, replay_h)
            bottom += replay_h + gap
        top = h - gap - status_h - gap
        area = (left, bottom, right - left, max(1.0, top - bottom))
        for page in (self.page, self._outgoing):
            if page is not None:
                page.scale = self.scale
                page.pos = (area[0], area[1])
                page.size = (area[2], area[3])
        self._area = area

    def show(self, key: str) -> None:
        if key == self.current or key not in self.pages:
            return
        self._outgoing = self.page
        self.page = self.pages[key]
        self.current = key
        self.rail.active = key
        self.rail.invalidate()
        self.relayout()
        area = self._area
        new = self.page
        new.pos = (area[0] + area[2], area[1])
        self.add_widget(new)
        Animation(pos=(area[0], area[1]), d=MOTION["page"], t=EASE).start(new)
        old = self._outgoing
        if old is not None:
            anim = Animation(pos=(area[0] - area[2], area[1]), d=MOTION["page"], t=EASE)
            anim.bind(on_complete=lambda _a, _w: self._drop(old))
            anim.start(old)

    def _drop(self, page: Page) -> None:
        if page.parent is self:
            self.remove_widget(page)
        if self._outgoing is page:
            self._outgoing = None

    def _select(self, key: str) -> None:
        if self.on_select is not None:
            self.on_select(key)
        self.show(key)

    def set_replay(self, visible: bool) -> None:
        if visible == (self.replay_strip.width > 0.0):
            return
        if not visible:
            self.replay_strip.size = (0.0, 0.0)
            self.replay_strip.pos = (-100.0, -100.0)
        else:
            self.replay_strip.size = (1.0, 1.0)
        self.relayout()

    def refresh(self, data: Any, dt: float) -> None:
        if self.page is not None:
            self.page.scale = self.scale
            self.page.refresh(data, dt)

    def redraw_theme(self) -> None:
        """After a palette change every painted widget draws itself again."""
        for widget in self.walk():
            invalidate = getattr(widget, "invalidate", None)
            if callable(invalidate):
                invalidate()
        self.relayout()
