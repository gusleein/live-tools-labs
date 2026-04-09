"""Тесты ChannelMap, ClipMap, GlobMatcher."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from tests.fixtures import make_song, MockLog, MockClip
from StageCtrl.utils.channel_map import ChannelMap
from StageCtrl.utils.clip_map import ClipMap
from StageCtrl.utils.glob_matcher import matches, filter_by_glob
from StageCtrl.parser.target_parser import ChannelSpec, ClipSpec


@pytest.fixture
def song():
    return make_song(("KICK", "BASS", "PAD", "KICK"), scenes=4)


@pytest.fixture
def log():
    return MockLog()


class TestGlobMatcher:
    def test_exact(self):
        assert matches("KICK", "KICK") is True

    def test_wildcard(self):
        assert matches("KICK DRUM", "KICK*") is True

    def test_no_match(self):
        assert matches("BASS", "KICK*") is False

    def test_case_insensitive(self):
        assert matches("kick", "KICK*") is True

    def test_filter(self):
        names = ["KICK", "KICK 2", "BASS", "PAD"]
        result = filter_by_glob(names, "KICK*")
        assert "KICK" in result
        assert "KICK 2" in result
        assert "BASS" not in result


class TestChannelMap:
    def test_resolve_by_name(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(name="KICK"))
        assert len(tracks) == 1
        assert tracks[0].name == "KICK"

    def test_resolve_group_idx(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(name="KICK", group_idx=2))
        assert len(tracks) == 1
        # Второй KICK — четвёртый трек
        assert tracks[0] is song.tracks[3]

    def test_resolve_all_in_group(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(name="KICK", all_in_group=True))
        assert len(tracks) == 2

    def test_resolve_all(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(all=True))
        assert len(tracks) == 4

    def test_resolve_glob(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(glob="K*"))
        assert len(tracks) == 2  # оба KICK

    def test_resolve_not_found(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(name="SNARE"))
        assert tracks == []
        assert log.has_error()

    def test_resolve_global_idx(self, song, log):
        cm = ChannelMap(song, log)
        tracks = cm.resolve(ChannelSpec(global_idx=1))
        assert tracks[0].name == "BASS"


class TestClipMap:
    def test_resolve_by_scene_idx(self, song, log):
        track = song.tracks[0]
        track.clip_slots[2].clip = MockClip("acid")
        cm = ClipMap(track, log)
        slots = cm.resolve(ClipSpec(scene_idx=2))
        assert len(slots) == 1
        assert slots[0] is track.clip_slots[2]

    def test_resolve_playing(self, song, log):
        track = song.tracks[0]
        slot = track.clip_slots[1]
        slot.clip = MockClip("loop")
        slot.fire()
        cm = ClipMap(track, log)
        slots = cm.resolve(ClipSpec(playing=True))
        assert len(slots) == 1
        assert slots[0] is slot

    def test_resolve_by_name(self, song, log):
        track = song.tracks[0]
        track.clip_slots[0].clip = MockClip("acid loop")
        cm = ClipMap(track, log)
        slots = cm.resolve(ClipSpec(clip_name="acid loop"))
        assert len(slots) == 1

    def test_resolve_by_glob(self, song, log):
        track = song.tracks[0]
        track.clip_slots[0].clip = MockClip("acid main")
        track.clip_slots[1].clip = MockClip("acid alt")
        cm = ClipMap(track, log)
        slots = cm.resolve(ClipSpec(clip_glob="acid*"))
        assert len(slots) == 2

    def test_resolve_none_returns_all(self, song, log):
        track = song.tracks[0]
        cm = ClipMap(track, log)
        slots = cm.resolve(None)
        assert len(slots) == len(track.clip_slots)
