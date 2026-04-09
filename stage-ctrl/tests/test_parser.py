"""Тесты DSLParser: разбор clip.name → Statement."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from StageCtrl.parser.dsl_parser import DSLParser
from StageCtrl.parser.arg_parser import ArgNumber, ArgFlag, ArgStr, ArgRamp, ArgDuration
from tests.fixtures import MockLog


@pytest.fixture
def parser():
    return DSLParser(MockLog())


class TestLabelStripping:
    def test_strips_label(self, parser):
        stmts = parser.parse("[DROP] BPM 145")
        assert len(stmts) == 1
        assert stmts[0].verb == "BPM"

    def test_no_label(self, parser):
        stmts = parser.parse("STOP")
        assert len(stmts) == 1
        assert stmts[0].verb == "STOP"

    def test_empty_label(self, parser):
        stmts = parser.parse("[] BPM 145")
        assert stmts[0].verb == "BPM"


class TestMultipleCommands:
    def test_semicolon_split(self, parser):
        stmts = parser.parse("[DROP] STOP ; BPM 145")
        assert len(stmts) == 2
        assert stmts[0].verb == "STOP"
        assert stmts[1].verb == "BPM"

    def test_three_commands(self, parser):
        stmts = parser.parse("STOP ; BPM 145 ; MUTE \"KICK\" ON")
        assert len(stmts) == 3


class TestTargetParsing:
    def test_no_target(self, parser):
        stmts = parser.parse("STOP")
        assert stmts[0].channel is None

    def test_named_channel(self, parser):
        stmts = parser.parse('MUTE "KICK" ON')
        ch = stmts[0].channel
        assert ch.name == "KICK"
        assert ch.group_idx == 1

    def test_all_target(self, parser):
        stmts = parser.parse("MUTE ALL OFF")
        assert stmts[0].channel.all is True

    def test_group_idx(self, parser):
        stmts = parser.parse('MUTE "KICK">2 ON')
        assert stmts[0].channel.group_idx == 2

    def test_glob_channel(self, parser):
        stmts = parser.parse('MUTE "KICK*" ON')
        assert stmts[0].channel.glob == "KICK*"

    def test_scene_clip(self, parser):
        stmts = parser.parse('LAUNCH "BASS":3')
        assert stmts[0].clip.scene_idx == 3

    def test_playing_clip(self, parser):
        stmts = parser.parse('STOP "KICK":@')
        assert stmts[0].clip.playing is True

    def test_clip_by_name(self, parser):
        stmts = parser.parse('LAUNCH "BASS"/"acid loop"')
        assert stmts[0].clip.clip_name == "acid loop"


class TestArgParsing:
    def test_number(self, parser):
        stmts = parser.parse("BPM 145")
        assert isinstance(stmts[0].args[0], ArgNumber)
        assert stmts[0].args[0].value == 145.0

    def test_flag_on(self, parser):
        stmts = parser.parse('MUTE "KICK" ON')
        assert isinstance(stmts[0].args[0], ArgFlag)
        assert stmts[0].args[0].value is True

    def test_flag_off(self, parser):
        stmts = parser.parse('MUTE "KICK" OFF')
        assert stmts[0].args[0].value is False

    def test_ramp(self, parser):
        stmts = parser.parse("BPM 145..175 outCubic 16bar")
        arg = stmts[0].args[0]
        assert isinstance(arg, ArgRamp)
        assert arg.spec.start == 145.0
        assert arg.spec.end == 175.0
        assert arg.spec.easing == "outCubic"
        assert arg.spec.duration_bars == 16.0

    def test_duration_fraction(self, parser):
        stmts = parser.parse('LOOP "BASS":@ 1/4')
        arg = stmts[0].args[0]
        assert isinstance(arg, ArgDuration)
        assert abs(arg.bars - 0.25) < 0.001
