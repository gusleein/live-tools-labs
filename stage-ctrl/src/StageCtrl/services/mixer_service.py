"""MixerService: управление громкостью, панорамой, mute, solo, send.

Все значения, принимаемые от пользователя, нормируются через ValueNormalizer.
Live API принимает значения в диапазоне 0.0..1.0 для громкости и sendов.

Аниматор используется для плавных изменений (ramp).
key для аниматора = (track_id, param_name) — уникален на каждый трек+параметр.
"""

from ..utils.normalizer import percent_to_normalized
from ..utils.return_resolver import get_return_track, letter_to_index

_VOLUME_KEY = "volume"
_SEND_KEY = "send"


class MixerService:

    def __init__(self, animator, log):
        self._animator = animator
        self._log = log

    def set_mute(self, track, value: bool):
        track.mute = value
        self._log.debug(f"MixerService: '{track.name}' mute={value}")

    def set_solo(self, track, value: bool):
        track.solo = value
        self._log.debug(f"MixerService: '{track.name}' solo={value}")

    def set_volume(self, track, value: float):
        """value: 0..100 (процент)."""
        norm = percent_to_normalized(value)
        track.mixer_device.volume.value = norm
        self._log.debug(f"MixerService: '{track.name}' volume={value}% ({norm:.3f})")

    def ramp_volume(self, track, start: float, end: float, easing: str, duration_bars: float):
        start_n = percent_to_normalized(start)
        end_n = percent_to_normalized(end)

        def setter(v):
            track.mixer_device.volume.value = v

        self._animator.animate(
            key=(id(track), _VOLUME_KEY),
            setter=setter,
            start=start_n,
            end=end_n,
            easing_name=easing,
            duration_bars=duration_bars,
        )

    def set_send(self, song, track, letter: str, value: float):
        """letter: 'A', 'B', ... value: 0..100."""
        try:
            idx = letter_to_index(letter)
        except ValueError:
            self._log.error(f"MixerService: invalid send letter '{letter}'")
            return
        sends = track.mixer_device.sends
        if idx >= len(sends):
            self._log.error(
                f"MixerService: send {letter} (idx={idx}) not found on '{track.name}'"
            )
            return
        norm = percent_to_normalized(value)
        sends[idx].value = norm
        self._log.debug(f"MixerService: '{track.name}' send {letter}={value}% ({norm:.3f})")

    def ramp_send(self, song, track, letter: str, start: float, end: float,
                  easing: str, duration_bars: float):
        try:
            idx = letter_to_index(letter)
        except ValueError:
            self._log.error(f"MixerService: invalid send letter '{letter}'")
            return
        sends = track.mixer_device.sends
        if idx >= len(sends):
            self._log.error(f"MixerService: send {letter} not found on '{track.name}'")
            return

        send_param = sends[idx]
        start_n = percent_to_normalized(start)
        end_n = percent_to_normalized(end)

        def setter(v):
            send_param.value = v

        self._animator.animate(
            key=(id(track), f"{_SEND_KEY}_{letter}"),
            setter=setter,
            start=start_n,
            end=end_n,
            easing_name=easing,
            duration_bars=duration_bars,
        )
