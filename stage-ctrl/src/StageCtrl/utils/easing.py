"""EasingLibrary: функции сглаживания анимации в стиле CSS.

t ∈ [0.0, 1.0] → возвращает нормализованный прогресс [0.0, 1.0].

Поддерживаемые функции:
  linear
  inQuad, outQuad, inOutQuad
  inCubic, outCubic, inOutCubic
  inQuart, outQuart, inOutQuart
  inSine, outSine, inOutSine
  inExpo, outExpo, inOutExpo
  inCirc, outCirc, inOutCirc
"""

import math


def _clamp(t: float) -> float:
    return max(0.0, min(1.0, t))


def linear(t: float) -> float:
    return _clamp(t)


def in_quad(t: float) -> float:
    t = _clamp(t)
    return t * t


def out_quad(t: float) -> float:
    t = _clamp(t)
    return t * (2.0 - t)


def in_out_quad(t: float) -> float:
    t = _clamp(t)
    if t < 0.5:
        return 2.0 * t * t
    return -1.0 + (4.0 - 2.0 * t) * t


def in_cubic(t: float) -> float:
    t = _clamp(t)
    return t * t * t


def out_cubic(t: float) -> float:
    t = _clamp(t) - 1.0
    return t * t * t + 1.0


def in_out_cubic(t: float) -> float:
    t = _clamp(t)
    if t < 0.5:
        return 4.0 * t * t * t
    return (t - 1.0) * (2.0 * t - 2.0) ** 2 + 1.0


def in_quart(t: float) -> float:
    t = _clamp(t)
    return t ** 4


def out_quart(t: float) -> float:
    t = _clamp(t) - 1.0
    return 1.0 - t ** 4


def in_out_quart(t: float) -> float:
    t = _clamp(t)
    if t < 0.5:
        return 8.0 * t ** 4
    t -= 1.0
    return 1.0 - 8.0 * t ** 4


def in_sine(t: float) -> float:
    t = _clamp(t)
    return 1.0 - math.cos((t * math.pi) / 2.0)


def out_sine(t: float) -> float:
    t = _clamp(t)
    return math.sin((t * math.pi) / 2.0)


def in_out_sine(t: float) -> float:
    t = _clamp(t)
    return -(math.cos(math.pi * t) - 1.0) / 2.0


def in_expo(t: float) -> float:
    t = _clamp(t)
    return 0.0 if t == 0.0 else 2.0 ** (10.0 * t - 10.0)


def out_expo(t: float) -> float:
    t = _clamp(t)
    return 1.0 if t == 1.0 else 1.0 - 2.0 ** (-10.0 * t)


def in_out_expo(t: float) -> float:
    t = _clamp(t)
    if t == 0.0:
        return 0.0
    if t == 1.0:
        return 1.0
    if t < 0.5:
        return 2.0 ** (20.0 * t - 10.0) / 2.0
    return (2.0 - 2.0 ** (-20.0 * t + 10.0)) / 2.0


def in_circ(t: float) -> float:
    t = _clamp(t)
    return 1.0 - math.sqrt(1.0 - t * t)


def out_circ(t: float) -> float:
    t = _clamp(t) - 1.0
    return math.sqrt(1.0 - t * t)


def in_out_circ(t: float) -> float:
    t = _clamp(t)
    if t < 0.5:
        return (1.0 - math.sqrt(1.0 - (2.0 * t) ** 2)) / 2.0
    return (math.sqrt(1.0 - (-2.0 * t + 2.0) ** 2) + 1.0) / 2.0


# Реестр по имени (lowercase camelCase и underscore оба работают)
_REGISTRY = {
    "linear": linear,
    "inquad": in_quad, "outquad": out_quad, "inoutquad": in_out_quad,
    "incubic": in_cubic, "outcubic": out_cubic, "inoutcubic": in_out_cubic,
    "inquart": in_quart, "outquart": out_quart, "inoutquart": in_out_quart,
    "insine": in_sine, "outsine": out_sine, "inoutsine": in_out_sine,
    "inexpo": in_expo, "outexpo": out_expo, "inoutexpo": in_out_expo,
    "incirc": in_circ, "outcirc": out_circ, "inoutcirc": in_out_circ,
}


def get(name: str):
    """Возвращает easing функцию по имени. Raises KeyError если не найдена."""
    key = name.lower().replace("_", "").replace("-", "")
    fn = _REGISTRY.get(key)
    if fn is None:
        raise KeyError(f"Unknown easing: {name!r}. Available: {list(_REGISTRY.keys())}")
    return fn


def known_names():
    return list(_REGISTRY.keys())
