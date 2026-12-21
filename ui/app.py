"""The PolarPrism program: one Kivy app fed by the Signal K tasks."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import Callable
from typing import Any

from kivy.app import App
from kivy.clock import Clock
from kivy.config import Config
from kivy.core.window import Keyboard, Window
from kivy.graphics import Callback

from signalk.derived import MAX_DAMPING_LEVEL, Deriver
from ui.pages.chart_page import ChartPage
from ui.pages.race_page import RacePage
from ui.pages.sail import SailPage
from ui.pages.setup_page import SetupPage
from ui.pages.wind_page import WindPage
from ui.shell import PlaceholderPage, Shell
from ui.theme import PALETTE_ORDER, PALETTES, THEME

_logger = logging.getLogger("polarprism")

FRAME_HZ = 20
PAGES = ("sail", "race", "chart", "wind", "setup")
TITLES = {"sail": "Sail", "race": "Race", "chart": "Chart", "wind": "Wind", "setup": "Setup"}

Config.set("kivy", "exit_on_escape", 0)


class PolarPrismApp(App):
    title = "PolarPrism"

    def __init__(self, config: Any, state: Any, shots: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.config_obj = config
        self.state = state
        self.shots = shots
        self.deriver = Deriver(
            damping_level=_damping_level(config.damping),
            stale_after=config.tile_stale_sec,
        )
        self.shell: Shell | None = None
        self._hook: Callback | None = None
        self._shot_queue: list[tuple[str, str]] = []
        self._clock_at = 0.0

    def build(self) -> Shell:
        pages = {key: PlaceholderPage(TITLES[key]) for key in PAGES}
        pages["sail"] = SailPage()
        pages["chart"] = ChartPage(self.state, self.config_obj)
        pages["wind"] = WindPage()
        pages["race"] = RacePage()
        pages["setup"] = SetupPage(self.state, self.config_obj)
        self.shell = Shell(pages, PAGES)
        self.shell.on_select = self.select
        self.shell.status.on_palette = self.cycle_palette
        self.shell.replay_strip.on_toggle = self.toggle_replay
        self.shell.replay_strip.on_stop = self.stop_replay
        if config_palette(self.config_obj) in PALETTES:
            THEME.set_palette(config_palette(self.config_obj))
        THEME.font_scale = font_scale(self.config_obj)
        self.shell.status.palette_label = PALETTES[THEME.palette_key].label
        return self.shell

    def on_start(self) -> None:
        super().on_start()
        Window.bind(on_key_up=self._on_key_up)
        Clock.schedule_interval(self._frame, 1.0 / FRAME_HZ)
        if self.shots:
            Clock.schedule_once(self._shoot_next, 2.5)

    def on_stop(self) -> None:
        from config import save_state

        save_state(self.state, self.config_obj)

    def _frame(self, dt: float) -> None:
        if self.shell is None:
            return
        now = time.time()
        data = self.deriver.snapshot(self.state, now, dt)
        self.shell.refresh(data, dt)
        status = self.shell.status
        status.link_ok = self.state.connected
        from signalk.alarms import banner, evaluate

        active = evaluate(self.state, self.config_obj)
        status.alarm = banner(active)
        if now - self._clock_at >= 1.0:
            self._clock_at = now
            status.clock = time.strftime("%H:%M:%S")
            status.gps = self.state.position.get("lat") is not None
            status.invalidate()
        self._replay(dt)

    def _replay(self, dt: float) -> None:
        shell = self.shell
        if shell is None:
            return
        session = getattr(self.state, "_replay_session", None)
        replaying = bool(getattr(self.state, "replay_active", False)) and session is not None
        shell.set_replay(replaying)
        shell.status.replay = "Replay" if replaying else ""
        if not replaying or session is None:
            return
        session.advance(self.state, max(1, int(dt * 1000)))
        strip = shell.replay_strip
        strip.label = f"{session.active_log_name}   {session.wall_current}   {session.speed_label}"
        strip.progress = float(session.progress_ratio or 0.0)
        strip.playing = not session.is_paused
        strip.invalidate()

    def toggle_replay(self) -> None:
        session = getattr(self.state, "_replay_session", None)
        if session is not None:
            session.toggle_pause()

    def stop_replay(self) -> None:
        state = self.state
        state.replay_active = False
        state.replay_log_path = ""
        state._replay_session = None
        state.connected = False
        state.sailing_log_active = False

    def _shoot_next(self, _dt: float = 0.0) -> None:
        shell = self.shell
        if shell is None:
            self.stop()
            return
        if not self._shot_queue:
            self._shot_queue = [(key, palette) for palette in PALETTE_ORDER for key in PAGES]
        key, palette = self._shot_queue[0]
        THEME.set_palette(palette)
        shell.show(key)
        shell.redraw_theme()
        Clock.schedule_once(self._arm_shot, 0.7)

    def _arm_shot(self, _dt: float) -> None:
        self._hook = Callback(self._shoot)
        Window.canvas.add(self._hook)

    def _shoot(self, _instruction: object) -> None:
        """Runs while the frame is fully drawn and not yet shown, so the pixels are complete."""
        if self._hook is not None:
            Window.canvas.remove(self._hook)
        key, palette = self._shot_queue.pop(0)
        os.makedirs(self.shots, exist_ok=True)
        target = os.path.abspath(os.path.join(self.shots, f"{key}-{palette}.png"))
        written = Window.screenshot(name=target)
        if written:
            os.replace(written, target)
        Clock.schedule_once(self._shoot_next if self._shot_queue else self.stop, 0.2)

    def cycle_palette(self) -> None:
        key = THEME.cycle_palette()
        self.config_obj.palette = key
        if self.shell is not None:
            self.shell.status.palette_label = PALETTES[key].label
            self.shell.redraw_theme()

    def set_damping(self, level: int) -> None:
        level = max(0, min(MAX_DAMPING_LEVEL, level))
        self.config_obj.damping = level
        self.deriver.set_damping(level)

    def _on_key_up(self, _window: Any, key: int, *_args: Any) -> bool:
        codes = Keyboard.keycodes
        if key in PAGE_KEYS:
            self.select(PAGE_KEYS[key])
        elif key == codes["f11"]:
            Window.fullscreen = not Window.fullscreen
        elif key == codes["p"]:
            self.cycle_palette()
        elif key == codes["escape"]:
            self._escape()
        else:
            return False
        return True

    def _escape(self) -> None:
        session = getattr(self.state, "_replay_session", None)
        if getattr(self.state, "replay_active", False) and session is not None:
            session.toggle_pause()

    def select(self, key: str) -> None:
        if self.shell is not None:
            self.shell.show(key)


def config_palette(config: Any) -> str:
    return getattr(config, "palette", "day")


def font_scale(config: Any) -> float:
    return float(getattr(config, "font_scale", 1.0))


def _damping_level(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 3


def _page_number_keys() -> dict[int, str]:
    keys: dict[int, str] = {}
    for number, name in enumerate(PAGES, start=1):
        for label in (str(number), f"numpad{number}"):
            code = Keyboard.keycodes.get(label)
            if code is not None:
                keys[code] = name
    return keys


PAGE_KEYS = _page_number_keys()


async def run_app(
    config: Any,
    state: Any,
    spawn_tasks: Callable[[], list[asyncio.Task[Any]]],
    shots: str = "",
) -> None:
    """Run the interface until the window closes, with the Signal K tasks beside it."""
    tasks = spawn_tasks()
    app = PolarPrismApp(config, state, shots=shots)
    try:
        await app.async_run(async_lib="asyncio")
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
