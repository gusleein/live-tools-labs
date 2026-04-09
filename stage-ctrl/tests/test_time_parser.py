"""Тесты TimeParser."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from StageCtrl.utils.time_parser import parse_bars, is_time_token, bars_to_seconds


class TestParseBars:
    def test_fraction(self):
        assert abs(parse_bars("1/4") - 0.25) < 1e-9

    def test_fraction_3_2(self):
        assert abs(parse_bars("3/2") - 1.5) < 1e-9

    def test_bar_unit(self):
        assert parse_bars("2bar") == 2.0
        assert parse_bars("16bar") == 16.0

    def test_ms_returns_negative(self):
        result = parse_bars("2000ms")
        assert result < 0
        assert abs(abs(result) - 2.0) < 1e-6

    def test_seconds_returns_negative(self):
        result = parse_bars("2s")
        assert result < 0
        assert abs(abs(result) - 2.0) < 1e-9

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            parse_bars("blah")


class TestIsTimeToken:
    def test_fraction(self):
        assert is_time_token("1/4") is True

    def test_bar(self):
        assert is_time_token("4bar") is True

    def test_ms(self):
        assert is_time_token("500ms") is True

    def test_number_is_not_time(self):
        assert is_time_token("145") is False

    def test_word_is_not_time(self):
        assert is_time_token("outCubic") is False


class TestBarsToSeconds:
    def test_one_bar_at_120_bpm(self):
        # 1 bar = 4 beats, 1 beat = 0.5s at 120 BPM → 2.0s
        assert abs(bars_to_seconds(1.0, 120.0) - 2.0) < 1e-9

    def test_quarter_bar_at_145_bpm(self):
        beat_duration = 60.0 / 145.0
        expected = 0.25 * 4 * beat_duration
        assert abs(bars_to_seconds(0.25, 145.0) - expected) < 1e-9
