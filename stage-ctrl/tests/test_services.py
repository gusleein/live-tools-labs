"""Тесты сервисов с mock объектами."""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from tests.fixtures import make_song, MockAnimator, MockLog
from StageCtrl.services.mixer_service import MixerService
from StageCtrl.services.tempo_service import TempoService
from StageCtrl.services.transport_service import TransportService
from StageCtrl.utils.normalizer import percent_to_normalized


@pytest.fixture
def song():
    return make_song(("KICK", "BASS", "PAD"), scenes=4, sends=2)


@pytest.fixture
def animator():
    return MockAnimator()


@pytest.fixture
def log():
    return MockLog()


class TestMixerService:
    def test_set_mute(self, song, animator, log):
        svc = MixerService(animator, log)
        track = song.tracks[0]
        svc.set_mute(track, True)
        assert track.mute is True
        svc.set_mute(track, False)
        assert track.mute is False

    def test_set_volume(self, song, animator, log):
        svc = MixerService(animator, log)
        track = song.tracks[0]
        svc.set_volume(track, 50.0)
        assert abs(track.mixer_device.volume.value - 0.5) < 1e-6

    def test_ramp_volume(self, song, animator, log):
        svc = MixerService(animator, log)
        track = song.tracks[0]
        svc.ramp_volume(track, 0.0, 100.0, "outCubic", 4.0)
        # MockAnimator применяет конечное значение
        assert abs(track.mixer_device.volume.value - 1.0) < 1e-6

    def test_set_send(self, song, animator, log):
        svc = MixerService(animator, log)
        track = song.tracks[0]
        svc.set_send(song, track, "A", 50.0)
        assert abs(track.mixer_device.sends[0].value - 0.5) < 1e-6

    def test_invalid_send_letter(self, song, animator, log):
        svc = MixerService(animator, log)
        track = song.tracks[0]
        svc.set_send(song, track, "Z", 50.0)
        assert log.has_error()


class TestTempoService:
    def test_set_bpm(self, song, animator, log):
        svc = TempoService(animator, log)
        svc.set_bpm(song, 165.0)
        assert song.tempo == 165.0

    def test_clamp_min(self, song, animator, log):
        svc = TempoService(animator, log)
        svc.set_bpm(song, 10.0)
        assert song.tempo == 60.0

    def test_clamp_max(self, song, animator, log):
        svc = TempoService(animator, log)
        svc.set_bpm(song, 999.0)
        assert song.tempo == 200.0

    def test_ramp_bpm(self, song, animator, log):
        svc = TempoService(animator, log)
        svc.ramp_bpm(song, 145.0, 175.0, "outCubic", 16.0)
        assert len(animator.calls) == 1
        assert animator.calls[0][0] == "animate"
        assert song.tempo == 175.0   # MockAnimator применяет конечное значение


class TestTransportService:
    def test_stop_all(self, song, log):
        svc = TransportService(log)
        from tests.fixtures import MockClip
        slot = song.tracks[0].clip_slots[0]
        slot.clip = MockClip("test clip")
        slot.fire()
        svc.stop_all(song)
        assert not slot.is_playing

    def test_launch_scene(self, song, log):
        svc = TransportService(log)
        svc.launch_scene(song, 0)
        assert song.scenes[0]._fired is True

    def test_launch_scene_out_of_range(self, song, log):
        svc = TransportService(log)
        svc.launch_scene(song, 100)
        assert log.has_error()

    def test_find_scene_by_name(self, song, log):
        svc = TransportService(log)
        i, scene = svc.find_scene_by_name(song, "Scene 2")
        assert i == 1
        assert scene is not None

    def test_find_scene_not_found(self, song, log):
        svc = TransportService(log)
        i, scene = svc.find_scene_by_name(song, "nonexistent")
        assert i is None
        assert log.has_error()
