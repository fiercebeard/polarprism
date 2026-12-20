"""Design board: the home screen in every palette and window size, shown with recorded sailing data.

python -m design.board --shots design/out    writes one PNG per combination
python -m design.board                       shows the screen live while a sailing log plays.
                                             Left and Right arrows change the palette.
"""

from __future__ import annotations

import argparse
import os

import ui  # noqa: F401  (prepares Kivy before it loads, so it stays first)
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Callback
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget

from design.sample import Sample, default_log, load_records, make_sample
from ui.pages.sail import SailPage
from ui.theme import PALETTE_ORDER, THEME

Size = tuple[int, int]

COMBOS: list[tuple[str, Size]] = [
    (palette, size) for palette in PALETTE_ORDER for size in ((1280, 800), (800, 480), (1920, 1080))
]


class Board(App):
    title = "PolarPrism design board"

    def __init__(self, shots: str = "") -> None:
        super().__init__()
        self.shots = shots
        self.root_w = FloatLayout()
        self.page: SailPage | None = None
        self.sample = Sample()
        self.combo = 0
        self._shot_i = 0
        self._record_index = 0
        self._records: list[dict] = []
        self._hook: Callback | None = None

    def build(self) -> Widget:
        return self.root_w

    def show(self, palette: str) -> None:
        THEME.set_palette(palette)
        self.page = SailPage()
        self.page.scale = THEME.scale
        self.page.refresh(self.sample, 0.0)
        self.page.dial.snap()
        self.page.refresh(self.sample, 0.0)
        self.root_w.clear_widgets()
        self.root_w.add_widget(self.page)

    def on_start(self) -> None:
        super().on_start()
        log = default_log()
        if log:
            self._records = load_records(log)
            self._record_index = len(self._records) * 2 // 3
            self.sample = make_sample(self._records, self._record_index)
        if self.shots:
            Clock.schedule_once(self._shoot_next, 0.6)
        else:
            self.show(PALETTE_ORDER[0])
            Window.bind(on_key_up=self._on_key, on_resize=self._rescale)
            Clock.schedule_interval(self._advance, 1.0 / 12.0)

    def _rescale(self, _w: object, w: float, h: float) -> None:
        THEME.set_scale(w, h)
        if self.page is not None:
            self.page.scale = THEME.scale

    def _advance(self, _dt: float) -> None:
        if self._records and self.page is not None:
            self._record_index = (self._record_index + 1) % len(self._records)
            self.sample = make_sample(self._records, self._record_index)
            self.page.refresh(self.sample, 1.0 / 12.0)

    def _on_key(self, _window: Widget, key: int, *_args: object) -> bool:
        if key not in (275, 276):
            return False
        step = 1 if key == 275 else -1
        self.combo = (self.combo + step) % len(PALETTE_ORDER)
        self.show(PALETTE_ORDER[self.combo])
        return True

    def _shoot_next(self, _dt: float) -> None:
        if self._shot_i >= len(COMBOS):
            self.stop()
            return
        palette, size = COMBOS[self._shot_i]
        Window.size = size
        self._rescale(None, size[0], size[1])
        self.show(palette)
        Clock.schedule_once(self._capture, 0.5)

    def _capture(self, _dt: float) -> None:
        self._hook = Callback(self._shoot)
        Window.canvas.add(self._hook)

    def _shoot(self, _instr: object) -> None:
        """Runs while the frame is fully drawn and not yet shown, so the pixels are complete."""
        if self._hook is not None:
            Window.canvas.remove(self._hook)
        palette, size = COMBOS[self._shot_i]
        os.makedirs(self.shots, exist_ok=True)
        target = os.path.abspath(
            os.path.join(self.shots, f"sail-{palette}-{size[0]}x{size[1]}.png")
        )
        written = Window.screenshot(name=target)
        if written:
            os.replace(written, target)
        self._shot_i += 1
        Clock.schedule_once(self._shoot_next, 0.2)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", default="")
    args = parser.parse_args()
    Window.size = (1280, 800)
    Board(shots=args.shots).run()


if __name__ == "__main__":
    main()
