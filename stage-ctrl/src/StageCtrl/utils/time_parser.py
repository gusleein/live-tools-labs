"""TimeParser: перевод музыкального времени в доли (bars).

Поддерживаемые форматы:
  1/4   → 0.25 bars
  3/2   → 1.5 bars
  2bar  → 2.0 bars
  16bar → 16.0 bars
  2500ms → 2.5 секунды (возвращаем как отрицательное для различения)
  2.5s   → 2.5 секунды

Для продолжительности анимации всегда возвращаем float:
  > 0 → bars
  < 0 → abs(value) = секунды (для конвертации в шаги через BPM)
"""

import re

_FRACTION_RE = re.compile(r"^(\d+)/(\d+)$")
_BAR_RE = re.compile(r"^(\d+(?:\.\d+)?)bar$", re.IGNORECASE)
_MS_RE = re.compile(r"^(\d+(?:\.\d+)?)ms$", re.IGNORECASE)
_S_RE = re.compile(r"^(\d+(?:\.\d+)?)s$", re.IGNORECASE)


def parse_bars(token: str) -> float:
    """Возвращает float bars. Raises ValueError если не распознано."""
    token = token.strip()

    m = _FRACTION_RE.match(token)
    if m:
        return int(m.group(1)) / int(m.group(2))

    m = _BAR_RE.match(token)
    if m:
        return float(m.group(1))

    m = _MS_RE.match(token)
    if m:
        ms = float(m.group(1))
        return -ms / 1000.0   # отрицательное = секунды

    m = _S_RE.match(token)
    if m:
        return -float(m.group(1))  # отрицательное = секунды

    raise ValueError(f"Cannot parse time: {token!r}")


def is_time_token(token: str) -> bool:
    """True если токен выглядит как музыкальное время."""
    t = token.strip()
    return bool(
        _FRACTION_RE.match(t)
        or _BAR_RE.match(t)
        or _MS_RE.match(t)
        or _S_RE.match(t)
    )


def bars_to_seconds(bars: float, bpm: float) -> float:
    """Перевод баров в секунды. 1 bar = 4 beats, 1 beat = 60/BPM sec."""
    return bars * 4.0 * (60.0 / bpm)
