"""Mock объекты для тестирования без Ableton.

Воспроизводят структуру Live Object Model (LOM):
  MockSong → MockTrack → MockClipSlot → MockClip
                       → MockDevice  → MockParameter

MockAnimator — заглушка, применяет start/end значение немедленно (без задержки).
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class MockParameter:
    name: str
    value: float = 0.0
    min: float = 0.0
    max: float = 1.0


@dataclass
class MockDevice:
    name: str
    parameters: List[MockParameter] = field(default_factory=list)

    def __post_init__(self):
        if not self.parameters:
            self.parameters = [MockParameter("Device On", 1.0, 0.0, 1.0)]


@dataclass
class MockMixerDevice:
    volume: MockParameter = field(default_factory=lambda: MockParameter("Volume", 0.85))
    sends: List[MockParameter] = field(default_factory=list)


@dataclass
class MockClip:
    name: str
    is_playing: bool = False


@dataclass
class MockClipSlot:
    clip: Optional[MockClip] = None
    _playing: bool = False
    _listeners: Dict[str, List] = field(default_factory=dict)

    @property
    def has_clip(self) -> bool:
        return self.clip is not None

    @property
    def is_playing(self) -> bool:
        return self._playing

    def fire(self):
        self._playing = True
        for fn in self._listeners.get("is_playing", []):
            fn()

    def stop(self):
        self._playing = False

    def add_is_playing_listener(self, fn):
        self._listeners.setdefault("is_playing", []).append(fn)

    def remove_is_playing_listener(self, fn):
        lst = self._listeners.get("is_playing", [])
        if fn in lst:
            lst.remove(fn)

    def is_playing_has_listener(self, fn):
        return fn in self._listeners.get("is_playing", [])


@dataclass
class MockTrack:
    name: str
    clip_slots: List[MockClipSlot] = field(default_factory=list)
    devices: List[MockDevice] = field(default_factory=list)
    mixer_device: MockMixerDevice = field(default_factory=MockMixerDevice)
    mute: bool = False
    solo: bool = False

    def __post_init__(self):
        if not self.clip_slots:
            self.clip_slots = [MockClipSlot() for _ in range(8)]


@dataclass
class MockScene:
    name: str
    _fired: bool = False

    def fire(self):
        self._fired = True


@dataclass
class MockSong:
    tracks: List[MockTrack] = field(default_factory=list)
    return_tracks: List[MockTrack] = field(default_factory=list)
    scenes: List[MockScene] = field(default_factory=list)
    tempo: float = 145.0
    clip_trigger_quantization: int = 4
    _listeners: Dict[str, List] = field(default_factory=dict)

    def stop_all_clips(self):
        for track in self.tracks:
            for slot in track.clip_slots:
                slot.stop()

    def add_tracks_listener(self, fn):
        self._listeners.setdefault("tracks", []).append(fn)

    def remove_tracks_listener(self, fn):
        lst = self._listeners.get("tracks", [])
        if fn in lst:
            lst.remove(fn)

    def tracks_has_listener(self, fn):
        return fn in self._listeners.get("tracks", [])


def make_song(track_names=("KICK", "BASS", "PAD"), scenes=3, sends=2) -> MockSong:
    """Собирает тестовый Song с заданными треками."""
    tracks = []
    for name in track_names:
        sends_list = [MockParameter(f"Send {chr(65+i)}", 0.0) for i in range(sends)]
        mixer = MockMixerDevice(
            volume=MockParameter("Volume", 0.85, 0.0, 1.0),
            sends=sends_list,
        )
        slots = [MockClipSlot() for _ in range(scenes)]
        track = MockTrack(name=name, clip_slots=slots, mixer_device=mixer)
        tracks.append(track)

    scene_list = [MockScene(name=f"Scene {i+1}") for i in range(scenes)]
    return MockSong(tracks=tracks, scenes=scene_list)


class MockAnimator:
    """Применяет значения мгновенно (без задержки), для синхронного тестирования."""

    def __init__(self):
        self.calls = []

    def animate(self, key, setter, start, end, easing_name, duration_bars):
        self.calls.append(("animate", key, start, end, easing_name, duration_bars))
        setter(end)   # применяем финальное значение сразу

    def animate_list(self, key, setter, values, interval_bars):
        self.calls.append(("animate_list", key, values))
        if values:
            setter(values[-1])

    def cancel(self, key):
        pass

    def cancel_all(self):
        pass


class MockLog:
    def __init__(self):
        self.messages = []

    def debug(self, msg):
        self.messages.append(("DEBUG", msg))

    def info(self, msg):
        self.messages.append(("INFO", msg))

    def error(self, msg):
        self.messages.append(("ERROR", msg))

    def has_error(self) -> bool:
        return any(lvl == "ERROR" for lvl, _ in self.messages)

    def errors(self):
        return [msg for lvl, msg in self.messages if lvl == "ERROR"]
