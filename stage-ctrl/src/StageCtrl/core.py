from ableton.v3.control_surface import ControlSurface

from .config import LOG_ENABLED, LOG_LEVEL, SILENT_FAIL
from .utils.logger import Logger
from .utils.listener_registry import ListenerRegistry
from .utils.channel_map import ChannelMap
from .utils.clip_map import ClipMap
from .utils.device_map import DeviceMap
from .utils.animator import Animator
from .parser.dsl_parser import DSLParser
from .routing.router import CommandRouter


class StageCtrl(ControlSurface):

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._log = Logger(LOG_ENABLED, LOG_LEVEL)
        self._log.info("StageCtrl: initializing")

        self._registry = ListenerRegistry(self._log)
        self._animator = Animator(self._tasks, self.song, self._log)
        self._parser = DSLParser(self._log)

        self._channel_map = None
        self._clip_maps = {}
        self._device_maps = {}

        self._router = CommandRouter(
            song_provider=self.song,
            animator=self._animator,
            log=self._log,
            silent_fail=SILENT_FAIL,
        )

        self._setup()
        self._log.info("StageCtrl: ready")

    def _setup(self):
        song = self.song()

        self._channel_map = ChannelMap(song, self._log)

        for track in song.tracks:
            self._clip_maps[id(track)] = ClipMap(track, self._log)
            self._device_maps[id(track)] = DeviceMap(track, self._log)

        self._registry.add(song, "tracks", self._on_tracks_changed)

        for track in song.tracks:
            self._subscribe_track_slots(track)

    def _subscribe_track_slots(self, track):
        for slot in track.clip_slots:
            handler = self._make_slot_handler(slot)
            self._registry.add(slot, "is_playing", handler)

    def _make_slot_handler(self, slot):
        def handler():
            if not slot.is_playing:
                return
            if not slot.has_clip:
                return
            name = slot.clip.name
            if not name.startswith("["):
                return
            self._log.debug(f"Command clip triggered: {name}")
            self._dispatch(name, slot)
        return handler

    def _dispatch(self, clip_name, slot):
        try:
            statements = self._parser.parse(clip_name)
            self._router.execute(
                statements,
                self._channel_map,
                self._clip_maps,
                self._device_maps,
            )
        except Exception as e:
            self._log.error(f"Dispatch error for '{clip_name}': {e}")
        finally:
            slot.stop()

    def _on_tracks_changed(self):
        self._log.info("Tracks changed — rebuilding maps")
        song = self.song()

        self._registry.remove_slot_listeners()
        self._channel_map.rebuild()

        self._clip_maps.clear()
        self._device_maps.clear()
        for track in song.tracks:
            self._clip_maps[id(track)] = ClipMap(track, self._log)
            self._device_maps[id(track)] = DeviceMap(track, self._log)

        for track in song.tracks:
            self._subscribe_track_slots(track)

    def disconnect(self):
        self._log.info("StageCtrl: disconnecting")
        self._animator.cancel_all()
        self._registry.remove_all()
        super().disconnect()
