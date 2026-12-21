"""The setup area: logging, replay, diagnostics, the polar builder and settings."""

from __future__ import annotations

import functools
import os
from typing import Any

from signalk.derived import Derived
from ui.pages.base import Page
from ui.theme import THEME
from ui.widgets.backdrop import Backdrop
from ui.widgets.controls import AdviceStrip, BigButton, Segmented
from ui.widgets.tile import DataTile

SAILS = ("Jib", "Genoa", "Spinnaker")
STATES = ("sailing", "motoring", "idle")
TABS = ("Logging", "Replay", "Diagnostics", "Builder", "Settings")


class SetupPage(Page):
    def __init__(self, state: Any, config: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.state = state
        self.config = config
        self.backdrop = Backdrop()
        self.tabs = Segmented(options=TABS, index=0, on_change=self._set_tab)
        self.strip = AdviceStrip()
        self.log_button = BigButton("Start log", on_release=self._toggle_log)
        self.state_seg = Segmented(options=STATES, index=0, on_change=self._set_state)
        self.sail_buttons = {s: BigButton(s) for s in SAILS}
        for _sail, _button in self.sail_buttons.items():
            _button.on_release = functools.partial(self._toggle_sail, _sail)
        self.replay_buttons: list[BigButton] = []
        self.play_button = BigButton("Pause", on_release=self._toggle_play)
        self.speed_button = BigButton("Speed", on_release=self._cycle_speed)
        self.stop_button = BigButton("Stop", on_release=self._stop_replay)
        self.diag_tile = DataTile()
        self.diag_tile.label = "Signals"
        self.diag_tile.unit = ""
        self.build_button = BigButton("Build polar", on_release=self._build)
        self.combine_button = BigButton("Combine", on_release=self._combine)
        self.group_buttons: list[BigButton] = []
        self.palette_seg = Segmented(
            options=("Day", "Dusk", "Night", "Sun"), index=0, on_change=self._set_palette
        )
        self.font_button = BigButton("Text size", on_release=self._cycle_font)
        self.damp_button = BigButton("Damping", on_release=self._cycle_damp)
        self.stale_button = BigButton("Stale after", on_release=self._cycle_stale)
        self.full_button = BigButton("Fullscreen", on_release=self._toggle_full)
        self.save_button = BigButton("Save settings", on_release=self._save)
        self.controls: list[Any] = [
            self.log_button,
            self.state_seg,
            *self.sail_buttons.values(),
            *self.replay_buttons,
            self.play_button,
            self.speed_button,
            self.stop_button,
            self.build_button,
            self.combine_button,
            *self.group_buttons,
            self.palette_seg,
            self.font_button,
            self.damp_button,
            self.stale_button,
            self.full_button,
            self.save_button,
        ]
        for child in (self.backdrop, self.tabs, self.strip, *self.controls, self.diag_tile):
            self.add_widget(child)
        self._tab = 0
        self._refresh_log()

    def _set_tab(self, index: int) -> None:
        self._tab = index
        self._queue()

    def relayout(self) -> None:
        w, h = self.width, self.height
        if w <= 0.0 or h <= 0.0:
            return
        gap = max(6.0, 10.0 * self.scale.factor)
        self.backdrop.pos = (0.0, 0.0)
        self.backdrop.size = (w, h)
        seg_h = max(self.scale.target * 0.72, h * 0.09)
        self.tabs.pos = (gap, h - gap - seg_h)
        self.tabs.size = (min(w - 2 * gap, self.scale.target * 6.5), seg_h)
        strip_h = max(self.scale.target, h * 0.10)
        self.strip.pos = (gap, gap)
        self.strip.size = (w - 2 * gap, strip_h)
        top = h - gap - seg_h - gap
        btn_h = max(self.scale.target, (top - strip_h - 2 * gap) * 0.14)
        visible: list[Any] = []
        if self._tab == 0:
            visible = [self.log_button, self.state_seg, *self.sail_buttons.values()]
        elif self._tab == 1:
            visible = [*self.replay_buttons, self.play_button, self.speed_button, self.stop_button]
        elif self._tab == 2:
            visible = [self.diag_tile]
        elif self._tab == 3:
            visible = [*self.group_buttons, self.build_button, self.combine_button]
        else:
            visible = [
                self.palette_seg,
                self.font_button,
                self.damp_button,
                self.stale_button,
                self.full_button,
                self.save_button,
            ]
        every = [*self.controls, self.diag_tile]
        y = top
        for widget in every:
            if widget not in visible:
                widget.size = (0.0, 0.0)
                continue
            if isinstance(widget, DataTile):
                widget.pos = (gap, strip_h + 2 * gap)
                widget.size = (w - 2 * gap, top - strip_h - 2 * gap)
            else:
                widget.pos = (gap, y - btn_h)
                widget.size = (min(w - 2 * gap, self.scale.target * 4.2), btn_h)
                y -= btn_h + gap
            widget.invalidate()

    def _refresh_log(self) -> None:
        self.log_button.label = "Stop log" if self.state.sailing_log_active else "Start log"
        self.log_button.selected = self.state.sailing_log_active
        for s, b in self.sail_buttons.items():
            b.selected = s in self.state.active_sails
        names = ("sailing", "motoring", "idle")
        self.state_seg.index = (
            names.index(self.state.sailing_state) if self.state.sailing_state in names else 0
        )

    def _toggle_log(self) -> None:
        self.state.sailing_log_active = not self.state.sailing_log_active
        self._refresh_log()

    def _set_state(self, index: int) -> None:
        self.state.sailing_state = STATES[index]

    def _toggle_sail(self, sail: str) -> None:
        if sail in self.state.active_sails:
            self.state.active_sails.remove(sail)
        else:
            self.state.active_sails.append(sail)
        self._refresh_log()

    def _replay_files(self) -> list[str]:
        log_dir = self.config.log_dir
        if not os.path.isdir(log_dir):
            return []
        return sorted(f for f in os.listdir(log_dir) if f.endswith(".jsonl"))

    def _toggle_play(self) -> None:
        session = getattr(self.state, "_replay_session", None)
        if session is not None:
            session.toggle_pause()

    def _cycle_speed(self) -> None:
        session = getattr(self.state, "_replay_session", None)
        if session is not None:
            session.speed_up()

    def _stop_replay(self) -> None:
        self.state.replay_active = False
        self.state.replay_log_path = ""
        self.state._replay_session = None
        self.state.connected = False
        self.state.sailing_log_active = False

    def _build(self) -> None:
        self.strip.headline = "Build"
        self.strip.detail = (
            "Polar Builder builds from logged sessions in the legacy tool; see manual."
        )
        self.strip.tone = "normal"

    def _combine(self) -> None:
        self._build()

    def _set_palette(self, index: int) -> None:
        THEME.set_palette(("day", "dusk", "night", "light")[index])
        self.config.palette = THEME.palette_key

    def _cycle_font(self) -> None:
        steps = (0.8, 1.0, 1.2, 1.4)
        self.config.font_scale = (
            steps[(steps.index(self.config.font_scale) + 1) % len(steps)]
            if self.config.font_scale in steps
            else 1.0
        )
        THEME.font_scale = self.config.font_scale

    def _cycle_damp(self) -> None:
        self.config.damping = (self.config.damping + 1) % 10

    def _cycle_stale(self) -> None:
        steps = (3.0, 6.0, 15.0, 60.0)
        self.config.tile_stale_sec = (
            steps[(steps.index(self.config.tile_stale_sec) + 1) % len(steps)]
            if self.config.tile_stale_sec in steps
            else 6.0
        )

    def _toggle_full(self) -> None:
        self.config.fullscreen = not self.config.fullscreen

    def _save(self) -> None:
        from config import save_config

        save_config(self.config)

    def refresh(self, data: Derived, dt: float) -> None:
        if self._tab == 0:
            self._refresh_log()
            self.strip.headline = "Logging"
            self.strip.detail = (
                f"{self.state.log_sample_count} samples written"
                if self.state.sailing_log_active
                else "Log stopped"
            )
            self.strip.tone = "good" if self.state.sailing_log_active else "normal"
        elif self._tab == 1:
            session = getattr(self.state, "_replay_session", None)
            self.play_button.label = "Play" if (session is None or session.is_paused) else "Pause"
            self.strip.headline = "Replay"
            self.strip.detail = (
                session.active_log_name if session is not None else "No replay loaded"
            )
            self.strip.tone = "normal"
        elif self._tab == 2:
            self.diag_tile.value = str(len(self.state.values))
            self.diag_tile.sub = "signals"
            self.diag_tile.sub_value = (
                f"{sum(1 for k in self.state.values if k in self.state.last_update)} fresh"
            )
            self.strip.headline = "Diagnostics"
            self.strip.detail = "Values update from the live feed"
            self.strip.tone = "normal"
        elif self._tab == 3:
            self.strip.headline = "Polar Builder"
            self.strip.detail = f"{len(self.state.polar_builder_groups)} groups"
            self.strip.tone = "normal"
        else:
            self.strip.headline = "Settings"
            self.strip.detail = f"{THEME.palette.label} · text {self.config.font_scale:g} · damping {self.config.damping}"
            self.strip.tone = "normal"
        self.strip.invalidate()
