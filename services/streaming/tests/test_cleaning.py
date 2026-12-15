from streaming.gateway.cleaning import clean_non_finite


def test_nan_and_infinity_become_none_with_paths():
    data = {"a": 1.5, "b": float("nan"), "c": {"d": float("inf")}, "e": [0.0, float("-inf")]}
    cleaned, flags = clean_non_finite(data)
    assert cleaned == {"a": 1.5, "b": None, "c": {"d": None}, "e": [0.0, None]}
    assert flags == ["nan_clipped:b", "nan_clipped:c.d", "nan_clipped:e[1]"]


def test_normal_values_are_untouched():
    data = {"x": 1, "y": "text", "z": None, "w": True}
    assert clean_non_finite(data) == (data, [])
