"""ValueNormalizer: перевод пользовательских значений (0-127, 0-100, dB)
в нормализованный float [0.0 .. 1.0], который принимает Live API.

Live хранит все параметры в диапазоне min..max, заданном для каждого Parameter.
Для треков:
  volume: 0.0 .. 1.0  (1.0 = 0 dB)
  pan:   -1.0 .. 1.0
  send:   0.0 .. 1.0

Мы принимаем от пользователя значения в диапазоне 0..100 (проценты),
а также прямые float 0.0..1.0 и MIDI 0..127.
"""


def percent_to_normalized(value: float) -> float:
    """0..100 → 0.0..1.0. Зажимает вне диапазона."""
    return max(0.0, min(1.0, value / 100.0))


def normalized_to_percent(value: float) -> float:
    """0.0..1.0 → 0..100."""
    return max(0.0, min(100.0, value * 100.0))


def midi_to_normalized(value: int) -> float:
    """0..127 → 0.0..1.0."""
    return max(0.0, min(1.0, value / 127.0))


def param_range_to_normalized(value: float, param) -> float:
    """Линейно нормирует value из диапазона [param.min, param.max] → [0,1].
    Используется для Device Parameters.
    """
    lo = param.min
    hi = param.max
    if hi == lo:
        return 0.0
    return max(0.0, min(1.0, (value - lo) / (hi - lo)))


def normalized_to_param_range(norm: float, param) -> float:
    """0.0..1.0 → [param.min, param.max]."""
    lo = param.min
    hi = param.max
    return lo + norm * (hi - lo)
