from .glob_matcher import glob_to_regex


class ClipMap:
    """Индекс клипов одного трека.

    Хранит список ClipSlot-ов и позволяет искать клипы по:
      - scene index (:N)
      - currently playing (:@)
      - имени или glob
    """

    def __init__(self, track, log):
        self._track = track
        self._log = log

    def resolve(self, spec):
        """ClipSpec → [ClipSlot, ...] со всеми подходящими слотами.

        spec.scene_idx      → int (0-based) — конкретная строка
        spec.playing        → True — текущий играющий слот
        spec.clip_name      → str — exact match
        spec.clip_glob      → str — glob
        spec.clip_nth       → int (1-based) — N-е совпадение (для glob/name)
        """
        slots = self._track.clip_slots

        if spec is None:
            return list(slots)

        if spec.scene_idx is not None:
            i = spec.scene_idx
            if 0 <= i < len(slots):
                return [slots[i]]
            self._log.error(f"ClipMap: scene index {i} out of range on '{self._track.name}'")
            return []

        if spec.playing:
            playing = [s for s in slots if s.is_playing and s.has_clip]
            return playing[:1]

        if spec.clip_name or spec.clip_glob:
            if spec.clip_name:
                rx = glob_to_regex(spec.clip_name)
            else:
                rx = glob_to_regex(spec.clip_glob)
            matched = [s for s in slots if s.has_clip and rx.match(s.clip.name)]
            if not matched:
                self._log.error(
                    f"ClipMap: no clips matching '{spec.clip_name or spec.clip_glob}' "
                    f"on '{self._track.name}'"
                )
                return []
            if spec.clip_nth:
                i = spec.clip_nth - 1
                if i < len(matched):
                    return [matched[i]]
                self._log.error(f"ClipMap: nth={spec.clip_nth} out of {len(matched)} matches")
                return []
            return matched

        return list(slots)
