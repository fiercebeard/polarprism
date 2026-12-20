from ui.palette import GLASS_DAY, GLASS_DUSK, GLASS_NIGHT, LIGHT_DAY, rgb
from ui.theme import PALETTE_ORDER, PALETTES, Theme


def test_rgb_is_scaled_to_unit_range_with_alpha() -> None:
    assert rgb("#000000") == (0.0, 0.0, 0.0, 1.0)
    assert rgb("#FFFFFF", 0.5) == (1.0, 1.0, 1.0, 0.5)


def test_every_palette_has_four_components_everywhere() -> None:
    for pal in (GLASS_DAY, GLASS_DUSK, GLASS_NIGHT, LIGHT_DAY):
        for field in pal.__dataclass_fields__:
            value = getattr(pal, field)
            if isinstance(value, tuple):
                assert len(value) == 4
                assert all(0.0 <= v <= 1.0 for v in value)


def test_night_palette_is_flagged_and_has_no_shadow() -> None:
    assert GLASS_NIGHT.night
    assert GLASS_NIGHT.shadow is None
    assert not GLASS_DAY.night


def test_theme_changes_only_for_a_new_palette() -> None:
    theme = Theme()
    before = theme.generation
    theme.set_palette("night")
    assert theme.palette is GLASS_NIGHT
    assert theme.generation == before + 1
    theme.set_palette("night")
    theme.set_palette("unknown")
    assert theme.generation == before + 1
    assert theme.palette_key == "night"


def test_theme_cycles_through_every_palette() -> None:
    theme = Theme()
    seen = [theme.cycle_palette() for _ in PALETTE_ORDER]
    assert seen == [*PALETTE_ORDER[1:], PALETTE_ORDER[0]]
    assert set(PALETTE_ORDER) == set(PALETTES)


def test_resizing_changes_the_scale_once() -> None:
    theme = Theme()
    before = theme.generation
    theme.set_scale(1600, 960)
    assert theme.scale.factor == 2.0
    assert theme.generation == before + 1
    theme.set_scale(1600, 960)
    assert theme.generation == before + 1
