"""RangeParser: разбор range-выражений DSL.

Два вида range:
  1. Explicit range (с шагом)
       1..100(n+5)     → [1, 6, 11, ..., 96, 101?] — шаг +5
       0..100(n*2)     → [0, 1, 2, 4, 8, ...] — удвоение (но ограниченно)
       Реализация: eval по безопасному выражению, стартуя с n=start

  2. Ramp (с easing)
       1..100 outCubic 4bar  → RampSpec(1, 100, "outCubic", 4.0)
       0..80 linear 2bar     → RampSpec(0, 80, "linear", 2.0)
       Реализация: Animator.animate()

Оба формата парсятся здесь; возвращаем typed dataclasses.
"""

import re
from dataclasses import dataclass
from typing import List, Optional

from .time_parser import parse_bars, is_time_token
from . import easing as easing_lib

_RANGE_RE = re.compile(r"^(-?\d+(?:\.\d+)?)\.\.(−?\d+(?:\.\d+)?)(.*)$")
_STEP_RE = re.compile(r"^\((.+)\)$")


@dataclass
class RampSpec:
    """Анимация с easing функцией. Обрабатывается Animator.animate()."""
    start: float
    end: float
    easing: str
    duration_bars: float


@dataclass
class ExplicitRange:
    """Список значений с равным интервалом. Обрабатывается Animator.animate_list()."""
    values: List[float]
    interval_bars: float  # интервал между шагами (0.0 = без задержки)


def parse_range(start_str: str, end_str: str, rest_tokens: list):
    """Парсит диапазон из токенов.

    start_str, end_str — строки числовых границ
    rest_tokens        — оставшиеся токены после диапазона

    Возвращает (result, consumed_count):
      result           — RampSpec или ExplicitRange
      consumed_count   — сколько токенов из rest_tokens потреблено
    """
    start = float(start_str)
    end = float(end_str)

    # Explicit step: (n+5), (n*2), ...
    if rest_tokens and _STEP_RE.match(rest_tokens[0]):
        expr = _STEP_RE.match(rest_tokens[0]).group(1)
        values = _eval_step_range(start, end, expr)
        interval = 0.0
        consumed = 1
        # Опциональный интервал после step: (n+5) 1/4
        if len(rest_tokens) > 1 and is_time_token(rest_tokens[1]):
            interval = abs(parse_bars(rest_tokens[1]))
            consumed = 2
        return ExplicitRange(values=values, interval_bars=interval), consumed

    # Ramp: easing_name duration
    easing_name = None
    duration = None
    consumed = 0
    if rest_tokens:
        candidate = rest_tokens[0]
        try:
            easing_lib.get(candidate)
            easing_name = candidate
            consumed = 1
        except KeyError:
            pass
    if easing_name and len(rest_tokens) > 1 and is_time_token(rest_tokens[1]):
        duration = abs(parse_bars(rest_tokens[1]))
        consumed = 2

    if easing_name and duration:
        return RampSpec(start=start, end=end, easing=easing_name, duration_bars=duration), consumed

    # Bare range без анимации → explicit list с шагом 1
    values = _linear_range(start, end, step=1.0)
    return ExplicitRange(values=values, interval_bars=0.0), consumed


def _eval_step_range(start: float, end: float, expr: str) -> List[float]:
    """Генерирует последовательность от start до end по выражению с n."""
    values = [start]
    n = start
    safe_globals = {"__builtins__": {}}
    for _ in range(10000):  # защита от бесконечного цикла
        try:
            n = float(eval(expr, safe_globals, {"n": n}))  # noqa: S307
        except Exception:
            break
        if (start <= end and n > end) or (start > end and n < end):
            break
        values.append(n)
    return values


def _linear_range(start: float, end: float, step: float) -> List[float]:
    values = []
    current = start
    while (step > 0 and current <= end) or (step < 0 and current >= end):
        values.append(current)
        current += step
    return values
