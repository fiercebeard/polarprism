from ui.tokens import MIN_TARGET, MIN_TARGET_FLOOR, Scale


def test_reference_window_has_unit_factor() -> None:
    assert Scale.for_window(800, 480).factor == 1.0


def test_larger_window_scales_with_the_smaller_ratio() -> None:
    assert Scale.for_window(1600, 960).factor == 2.0
    assert Scale.for_window(1920, 480).factor == 1.0


def test_factor_is_clamped() -> None:
    assert Scale.for_window(200, 200).factor == 0.5
    assert Scale.for_window(8000, 8000).factor == 3.0


def test_touch_targets_stay_usable_on_small_and_large_windows() -> None:
    assert Scale.for_window(800, 480).target == MIN_TARGET
    assert Scale.for_window(1600, 960).target == 2 * MIN_TARGET
    assert Scale.for_window(320, 200).target >= MIN_TARGET_FLOOR


def test_units_follow_the_factor() -> None:
    scale = Scale.for_window(1200, 720)
    assert scale.u(10) == 15.0


def test_font_scale_applies_and_is_bounded() -> None:
    base = Scale.for_window(800, 480)
    larger = Scale.for_window(800, 480, font_scale=1.2)
    smaller = Scale.for_window(800, 480, font_scale=0.2)
    assert larger.font("value") > base.font("value")
    assert smaller.font_scale == 0.7
