from .glob_matcher import glob_to_regex


class ChannelMap:
    """Индекс треков Live Set по имени.

    Строится один раз при старте и перестраивается при изменении треков.
    Позволяет разрешить DSL-адрес канала ("KICK", "KICK*", ALL, #N) в
    список Live Track объектов без перебора всех треков на каждую команду.

    Индексируем только song.tracks (не return_tracks и не master_track),
    потому что command clips могут лежать только на обычных треках.
    Для return треков используется ReturnResolver (по букве A/B/C...).
    """

    def __init__(self, song, log):
        self._song = song
        self._log = log
        self._by_name = {}   # lower_name → [track, ...]
        self._ordered = []   # [track, ...] — сохраняем порядок
        self.rebuild()

    def rebuild(self):
        self._by_name.clear()
        self._ordered = list(self._song.tracks)
        for track in self._ordered:
            key = track.name.lower()
            self._by_name.setdefault(key, []).append(track)
        self._log.debug(f"ChannelMap: {len(self._ordered)} tracks indexed")

    def resolve(self, spec) -> list:
        """Принимает ChannelSpec (из TargetParser) → [Track, ...].

        Возможные варианты spec:
          spec.all       → True: вернуть все треки
          spec.global_idx → int: трек по позиции (0-based)
          spec.name      → str: точное совпадение имени (case-insensitive)
          spec.glob      → str: glob по имени
          spec.group_idx → int: N-е вхождение по имени (1-based, default=1)
        """
        if spec.all:
            return list(self._ordered)

        if spec.global_idx is not None:
            i = spec.global_idx
            if 0 <= i < len(self._ordered):
                return [self._ordered[i]]
            self._log.error(f"ChannelMap: global index #{i} out of range")
            return []

        if spec.glob:
            rx = glob_to_regex(spec.glob)
            matches = [t for t in self._ordered if rx.match(t.name)]
            self._log.debug(f"ChannelMap: glob '{spec.glob}' → {len(matches)} tracks")
            return matches

        # точное имя
        key = spec.name.lower()
        candidates = self._by_name.get(key, [])
        if not candidates:
            self._log.error(f"ChannelMap: track '{spec.name}' not found")
            return []

        if spec.all_in_group:
            return list(candidates)

        idx = spec.group_idx - 1   # group_idx 1-based → 0-based
        if idx < len(candidates):
            return [candidates[idx]]

        self._log.error(
            f"ChannelMap: '{spec.name}' occurrence {spec.group_idx} not found "
            f"(only {len(candidates)} exist)"
        )
        return []
