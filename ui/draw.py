"""Drawing helpers shared by every widget: text, smooth lines, arcs, sectors, panels."""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Sequence
from typing import Any

from kivy.core.text import Label as CoreLabel
from kivy.graphics import (
    BoxShadow,
    Mesh,
    Rectangle,
    SmoothEllipse,
    SmoothLine,
    SmoothRoundedRectangle,
)
from kivy.graphics import (
    Color as SetColor,
)

from ui.fonts import font_path
from ui.palette import Color

Pt = tuple[float, float]

_TEXT_CACHE_MAX = 900
_textures: OrderedDict[tuple, Any] = OrderedDict()

HALIGN = {"left": 0.0, "center": -0.5, "right": -1.0}
VALIGN = {"bottom": 0.0, "middle": -0.5, "top": -1.0}


def bxy(cx: float, cy: float, r: float, bearing: float) -> Pt:
    """A point on a circle. Bearings follow the compass: 0 is up, clockwise."""
    a = math.radians(bearing)
    return (cx + r * math.sin(a), cy + r * math.cos(a))


def wrap360(angle: float) -> float:
    return angle % 360.0


def angle_delta(a: float, b: float) -> float:
    """Signed shortest difference b - a, in the range -180..180."""
    return (b - a + 180.0) % 360.0 - 180.0


def text_texture(text: str, size: float, color: Color, bold: bool = False) -> Any:
    size = max(6.0, round(size * 2.0) / 2.0)
    key = (text, size, color, bold)
    tex = _textures.get(key)
    if tex is None:
        label = CoreLabel(text=text, font_name=font_path(bold), font_size=size, color=color)
        label.refresh()
        tex = label.texture
        if len(_textures) >= _TEXT_CACHE_MAX:
            _textures.popitem(last=False)
        _textures[key] = tex
    else:
        _textures.move_to_end(key)
    return tex


def text_width(text: str, size: float, color: Color = (1, 1, 1, 1), bold: bool = False) -> float:
    tex = text_texture(text, size, color, bold)
    return float(tex.size[0]) if tex is not None else 0.0


def text(
    s: str,
    x: float,
    y: float,
    size: float,
    color: Color,
    bold: bool = False,
    halign: str = "center",
    valign: str = "middle",
) -> Pt:
    tex = text_texture(s, size, color, bold)
    if tex is None:
        return (0.0, 0.0)
    tw, th = tex.size
    SetColor(1.0, 1.0, 1.0, 1.0)
    Rectangle(
        texture=tex,
        pos=(x + tw * HALIGN[halign], y + th * VALIGN[valign]),
        size=(tw, th),
    )
    return (tw, th)


def fit_size(s: str, size: float, max_width: float, bold: bool = False) -> float:
    """The largest size, up to ``size``, at which ``s`` fits in ``max_width``."""
    width = text_width(s, size, (1, 1, 1, 1), bold)
    if width <= 0.0 or width <= max_width:
        return size
    return max(6.0, size * max_width / width)


def line(points: list[float], width: float, color: Color, glow: bool = False) -> None:
    if len(points) < 4:
        return
    if glow:
        SetColor(color[0], color[1], color[2], color[3] * 0.32)
        SmoothLine(points=points, width=width * 3.2)
    SetColor(*color)
    SmoothLine(points=points, width=width)


def arc_points(
    cx: float, cy: float, r: float, b0: float, b1: float, step: float = 2.0
) -> list[float]:
    n = max(2, int(abs(b1 - b0) / step) + 1)
    pts: list[float] = []
    for i in range(n + 1):
        x, y = bxy(cx, cy, r, b0 + (b1 - b0) * i / n)
        pts.extend((x, y))
    return pts


def circle(cx: float, cy: float, r: float, width: float, color: Color, glow: bool = False) -> None:
    line(arc_points(cx, cy, r, 0.0, 360.0, 4.0), width, color, glow)


def dashed(p0: Pt, p1: Pt, width: float, color: Color, dash: float = 9.0, gap: float = 6.0) -> None:
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length < 1.0:
        return
    ux, uy = dx / length, dy / length
    t = 0.0
    while t < length:
        end = min(t + dash, length)
        line(
            [p0[0] + ux * t, p0[1] + uy * t, p0[0] + ux * end, p0[1] + uy * end],
            width,
            color,
        )
        t = end + gap


def sector(
    cx: float,
    cy: float,
    r_in: float,
    r_out: float,
    b0: float,
    b1: float,
    color: Color,
    step: float = 2.0,
) -> None:
    n = max(2, int(abs(b1 - b0) / step) + 1)
    verts: list[float] = []
    for i in range(n + 1):
        b = b0 + (b1 - b0) * i / n
        xo, yo = bxy(cx, cy, r_out, b)
        xi, yi = bxy(cx, cy, r_in, b)
        verts.extend((xo, yo, 0.0, 0.0, xi, yi, 0.0, 0.0))
    SetColor(*color)
    Mesh(vertices=verts, indices=list(range((n + 1) * 2)), mode="triangle_strip")


def polygon(points: list[Pt], color: Color) -> None:
    """Fill a convex polygon."""
    if len(points) < 3:
        return
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    verts = [cx, cy, 0.0, 0.0]
    for x, y in points:
        verts.extend((x, y, 0.0, 0.0))
    verts.extend((points[0][0], points[0][1], 0.0, 0.0))
    SetColor(*color)
    Mesh(vertices=verts, indices=list(range(len(points) + 2)), mode="triangle_fan")


def arrow_head(cx: float, cy: float, r: float, bearing: float, length: float, color: Color) -> None:
    """A filled arrow tip that ends at radius ``r`` on ``bearing``, pointing outward."""
    a = math.radians(bearing)
    dx, dy = math.sin(a), math.cos(a)
    px, py = math.cos(a), -math.sin(a)
    tip = bxy(cx, cy, r, bearing)
    half = length * 0.42
    bx, by = tip[0] - dx * length, tip[1] - dy * length
    polygon(
        [(tip[0], tip[1]), (bx + px * half, by + py * half), (bx - px * half, by - py * half)],
        color,
    )


def panel(
    pos: Pt,
    size: Pt,
    radius: float,
    fill: Color | None,
    border: Color | None,
    border_width: float,
    shadow: Color | None,
) -> None:
    x, y = pos
    w, h = size
    radius = max(0.0, min(radius, w / 2.0, h / 2.0))
    radii = [radius] * 4
    if shadow is not None and radius > 0.0:
        SetColor(*shadow)
        BoxShadow(
            pos=(x, y),
            size=(w, h),
            offset=(0.0, -3.0),
            blur_radius=max(8.0, radius * 1.3),
            spread_radius=(-radius * 0.35, -radius * 0.35),
            border_radius=radii,
        )
    if radius > 0.0:
        if border is not None and border_width > 0.0:
            SetColor(*border)
            SmoothRoundedRectangle(pos=(x, y), size=(w, h), radius=radii)
            inner = [max(0.0, radius - border_width)] * 4
            if fill is not None:
                SetColor(*fill)
                SmoothRoundedRectangle(
                    pos=(x + border_width, y + border_width),
                    size=(max(0.0, w - 2 * border_width), max(0.0, h - 2 * border_width)),
                    radius=inner,
                )
        elif fill is not None:
            SetColor(*fill)
            SmoothRoundedRectangle(pos=(x, y), size=(w, h), radius=radii)
    else:
        if fill is not None:
            SetColor(*fill)
            Rectangle(pos=(x, y), size=(w, h))
        if border is not None and border_width > 0.0:
            line(
                [x, y, x + w, y, x + w, y + h, x, y + h, x, y],
                border_width,
                border,
            )


def sparkline(
    x: float, y: float, w: float, h: float, data: Sequence[float], color: Color, fill: bool = True
) -> None:
    """A compact history with the newest value at the right."""
    if len(data) < 2 or w < 4.0 or h < 4.0:
        return
    pad = h * 0.16
    lo, hi = min(data), max(data)
    span = (hi - lo) or 1.0
    n = len(data)
    pts: list[float] = []
    verts: list[float] = []
    for i, v in enumerate(data):
        px = x + w * i / (n - 1)
        py = y + pad + (v - lo) / span * (h - 2 * pad)
        pts.extend((px, py))
        if fill:
            verts.extend((px, py, 0.0, 0.0, px, y + pad * 0.3, 0.0, 0.0))
    if fill:
        SetColor(color[0], color[1], color[2], color[3] * 0.22)
        Mesh(vertices=verts, indices=list(range(n * 2)), mode="triangle_strip")
    line(pts, max(1.0, h * 0.075), color)
    dot = h * 0.13
    SetColor(*color)
    SmoothEllipse(pos=(pts[-2] - dot, pts[-1] - dot), size=(2 * dot, 2 * dot))


def gradient(pos: Pt, size: Pt, top: Color, bottom: Color, bands: int = 28) -> None:
    x0, y0 = pos
    w, h = size
    band_h = h / bands
    for i in range(bands):
        t = (i + 0.5) / bands
        color = tuple(bottom[k] + (top[k] - bottom[k]) * t for k in range(4))
        SetColor(*color)
        Rectangle(pos=(x0, y0 + i * band_h), size=(w, band_h + 1.0))
