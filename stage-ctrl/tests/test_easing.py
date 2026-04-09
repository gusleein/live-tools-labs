"""Тесты EasingLibrary."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from StageCtrl.utils.easing import get, linear, out_cubic, in_sine


class TestEasingBoundaries:
    def test_linear_boundaries(self):
        assert linear(0.0) == 0.0
        assert linear(1.0) == 1.0

    def test_out_cubic_boundaries(self):
        assert abs(out_cubic(0.0)) < 1e-9
        assert abs(out_cubic(1.0) - 1.0) < 1e-9

    def test_in_sine_boundaries(self):
        assert abs(in_sine(0.0)) < 1e-9
        assert abs(in_sine(1.0) - 1.0) < 1e-9

    def test_clamp_over_1(self):
        assert linear(1.5) == 1.0

    def test_clamp_under_0(self):
        assert linear(-0.5) == 0.0


class TestEasingRegistry:
    def test_get_known(self):
        fn = get("outCubic")
        assert callable(fn)

    def test_get_case_insensitive(self):
        fn1 = get("outcubic")
        fn2 = get("outCubic")
        assert fn1 is fn2

    def test_get_unknown_raises(self):
        with pytest.raises(KeyError):
            get("notAnEasing")

    def test_out_cubic_midpoint_greater_than_half(self):
        # outCubic: быстрый старт, медленный финиш
        assert out_cubic(0.5) > 0.5
