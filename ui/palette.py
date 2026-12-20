"""Colour palettes. Every colour a screen uses comes from one of these."""

from __future__ import annotations

from dataclasses import dataclass

Color = tuple[float, float, float, float]


def rgb(hex_text: str, alpha: float = 1.0) -> Color:
    h = hex_text.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
        alpha,
    )


@dataclass(frozen=True)
class Palette:
    key: str
    label: str
    night: bool
    bg_top: Color
    bg_bottom: Color
    panel: Color
    panel_border: Color
    text: Color
    muted: Color
    dim: Color
    good: Color
    warn: Color
    alarm: Color
    accent: Color
    true_wind: Color
    app_wind: Color
    heading: Color
    cog: Color
    waypoint: Color
    layline: Color
    shift: Color
    shadow: Color | None


GLASS_DAY = Palette(
    key="day",
    label="Day",
    night=False,
    bg_top=rgb("#0B1B33"),
    bg_bottom=rgb("#040A16"),
    panel=rgb("#FFFFFF", 0.055),
    panel_border=rgb("#FFFFFF", 0.11),
    text=rgb("#F4F8FF"),
    muted=rgb("#A4B8D4"),
    dim=rgb("#62799C"),
    good=rgb("#3DDC97"),
    warn=rgb("#FFBF3F"),
    alarm=rgb("#FF4D6D"),
    accent=rgb("#46C6FF"),
    true_wind=rgb("#46C6FF"),
    app_wind=rgb("#FF9A3E"),
    heading=rgb("#FFFFFF"),
    cog=rgb("#B9A6FF"),
    waypoint=rgb("#F08BE8"),
    layline=rgb("#46C6FF", 0.6),
    shift=rgb("#46C6FF", 0.2),
    shadow=rgb("#000000", 0.5),
)

GLASS_DUSK = Palette(
    key="dusk",
    label="Dusk",
    night=False,
    bg_top=rgb("#070F20"),
    bg_bottom=rgb("#03060D"),
    panel=rgb("#FFFFFF", 0.035),
    panel_border=rgb("#FFFFFF", 0.07),
    text=rgb("#C9D6E8"),
    muted=rgb("#7D91AE"),
    dim=rgb("#46587A"),
    good=rgb("#2FB57F"),
    warn=rgb("#D9A136"),
    alarm=rgb("#E04560"),
    accent=rgb("#3AA6D8"),
    true_wind=rgb("#3AA6D8"),
    app_wind=rgb("#D98A38"),
    heading=rgb("#D5DFEC"),
    cog=rgb("#8F84C9"),
    waypoint=rgb("#C46FBF"),
    layline=rgb("#3AA6D8", 0.55),
    shift=rgb("#3AA6D8", 0.18),
    shadow=None,
)

GLASS_NIGHT = Palette(
    key="night",
    label="Night",
    night=True,
    bg_top=rgb("#030000"),
    bg_bottom=rgb("#000000"),
    panel=rgb("#FF3B30", 0.07),
    panel_border=rgb("#FF3B30", 0.22),
    text=rgb("#FF6A57"),
    muted=rgb("#C0483A"),
    dim=rgb("#7A2A21"),
    good=rgb("#FFB000"),
    warn=rgb("#FFB000"),
    alarm=rgb("#FF3B30"),
    accent=rgb("#FF6A57"),
    true_wind=rgb("#FF8A5C"),
    app_wind=rgb("#FFB000"),
    heading=rgb("#FF6A57"),
    cog=rgb("#FF6A57", 0.8),
    waypoint=rgb("#FFB000"),
    layline=rgb("#FF6A57", 0.55),
    shift=rgb("#FF3B30", 0.22),
    shadow=None,
)

LIGHT_DAY = Palette(
    key="light",
    label="Sunlight",
    night=False,
    bg_top=rgb("#F4F7FA"),
    bg_bottom=rgb("#E8EEF4"),
    panel=rgb("#FFFFFF"),
    panel_border=rgb("#D3DCE5"),
    text=rgb("#0C1A2B"),
    muted=rgb("#55677D"),
    dim=rgb("#93A1B3"),
    good=rgb("#0A8A62"),
    warn=rgb("#B8730A"),
    alarm=rgb("#C8102E"),
    accent=rgb("#0A7FB5"),
    true_wind=rgb("#0A7FB5"),
    app_wind=rgb("#C25A0E"),
    heading=rgb("#0C1A2B"),
    cog=rgb("#6B4FBB"),
    waypoint=rgb("#A238A8"),
    layline=rgb("#0A7FB5", 0.7),
    shift=rgb("#0A7FB5", 0.16),
    shadow=rgb("#1B2B3D", 0.14),
)
