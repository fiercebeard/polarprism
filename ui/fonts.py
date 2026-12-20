"""The bundled font. B612 was drawn for aircraft cockpit displays."""

from __future__ import annotations

import os

_FONT_DIR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "b612")
)

FONT_REGULAR = os.path.join(_FONT_DIR, "B612-Regular.ttf")
FONT_BOLD = os.path.join(_FONT_DIR, "B612-Bold.ttf")


def font_path(bold: bool) -> str:
    return FONT_BOLD if bold else FONT_REGULAR
