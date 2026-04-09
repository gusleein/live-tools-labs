"""TransportService: управление воспроизведением Live Set.

Операции:
  stop_all()       — остановить всё воспроизведение (Song.stop_all_clips)
  stop_slot(slot)  — остановить конкретный ClipSlot
  launch_slot(slot) — запустить ClipSlot
  launch_scene(song, idx) — запустить сцену по индексу
  find_scene(song, query) — найти сцену по индексу или имени
"""


class TransportService:

    def __init__(self, log):
        self._log = log

    def stop_all(self, song):
        song.stop_all_clips()
        self._log.info("TransportService: stop all clips")

    def stop_slot(self, slot):
        if slot.has_clip:
            slot.stop()

    def launch_slot(self, slot):
        if slot.has_clip:
            slot.fire()
        else:
            self._log.error("TransportService: launch_slot — slot has no clip")

    def launch_scene(self, song, idx: int):
        scenes = song.scenes
        if 0 <= idx < len(scenes):
            scenes[idx].fire()
            self._log.info(f"TransportService: launched scene {idx}")
        else:
            self._log.error(f"TransportService: scene index {idx} out of range")

    def find_scene_by_name(self, song, name: str):
        for i, scene in enumerate(song.scenes):
            if scene.name.lower() == name.lower():
                return i, scene
        self._log.error(f"TransportService: scene '{name}' not found")
        return None, None
