"""TempoService: управление темпом.

BPM в Ableton хранится в song.tempo (float, 60..200).
Запись напрямую: song.tempo = 145.0

Анимация (плавный разгон/замедление) — через Animator.animate().
"""

from ..utils.normalizer import param_range_to_normalized, normalized_to_param_range

_MIN_BPM = 60.0
_MAX_BPM = 200.0


class TempoService:

    def __init__(self, animator, log):
        self._animator = animator
        self._log = log

    def set_bpm(self, song, bpm: float):
        bpm = max(_MIN_BPM, min(_MAX_BPM, bpm))
        song.tempo = bpm
        self._log.info(f"TempoService: BPM → {bpm}")

    def ramp_bpm(self, song, start: float, end: float, easing: str, duration_bars: float):
        """Плавно изменяет BPM с easing-анимацией."""
        start = max(_MIN_BPM, min(_MAX_BPM, start))
        end = max(_MIN_BPM, min(_MAX_BPM, end))

        def setter(v):
            song.tempo = v

        self._animator.animate(
            key="song.tempo",
            setter=setter,
            start=start,
            end=end,
            easing_name=easing,
            duration_bars=duration_bars,
        )
        self._log.info(f"TempoService: ramp {start}→{end} {easing} {duration_bars}bar")
