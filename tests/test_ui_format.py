from ui.format import bearing, delta_word, downsample, num, percent, side, signed, wind_angle


def test_missing_values_read_as_dashes() -> None:
    assert num(None) == "---"
    assert bearing(None) == "---\u00b0"
    assert wind_angle(None) == "---"
    assert percent(None) == "---"
    assert side(None) is None


def test_numbers_use_the_requested_decimals() -> None:
    assert num(3.19) == "3.19"
    assert num(5.24, 1) == "5.2"


def test_bearings_are_three_digits_and_wrap() -> None:
    assert bearing(265.4) == "265\u00b0"
    assert bearing(361.2) == "001\u00b0"
    assert bearing(-0.4) == "000\u00b0"


def test_wind_angle_names_its_side() -> None:
    assert wind_angle(38.2) == "38 S"
    assert wind_angle(-41.4) == "41 P"
    assert side(0.0) == "S"


def test_signed_and_delta_word() -> None:
    assert signed(0.26) == "+0.26"
    assert delta_word(-0.26) == "0.3 under"
    assert delta_word(0.0) == "on target"


def test_percent_rounds() -> None:
    assert percent(84.2) == "84%"


def test_downsample_keeps_ends_and_count() -> None:
    assert downsample([], 5) == []
    assert downsample([1.0, 2.0], 5) == [1.0, 2.0]
    values = [float(i) for i in range(100)]
    sampled = downsample(values, 10)
    assert len(sampled) == 10
    assert sampled[0] == 0.0
    assert sampled[-1] == 99.0
