"""ArgParser: распознавание типов аргументов DSL.

Каждый токен (строка без пробелов, либо "строка в кавычках")
преобразуется в типизированный объект. Порядок проверки важен.

Типы аргументов:
  Number     — числовой литерал: 145, 0.85, -3.0
  Flag       — ON / OFF
  Keyword    — RND, ALL, RAMP
  Duration   — музыкальное время: 1/4, 2bar, 2500ms, 2.5s
  Array      — [3,2,6,1]
  RampSpec   — 1..100 outCubic 4bar  (парсится совместно с range_parser)
  ExplRange  — 1..100(n+5)           (парсится совместно с range_parser)
  Str        — любой остаток в кавычках или строки без кавычек
"""

import re
from dataclasses import dataclass, field
from typing import List, Any, Optional

from ..utils.time_parser import is_time_token, parse_bars
from ..utils.range_parser import parse_range, RampSpec, ExplicitRange

_NUMBER_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_ARRAY_RE = re.compile(r"^\[([^\]]*)\]$")
_RANGE_RE = re.compile(r"^(-?\d+(?:\.\d+)?)\.\.(−?\d+(?:\.\d+)?)$")


@dataclass
class ArgNumber:
    value: float


@dataclass
class ArgFlag:
    value: bool  # True = ON, False = OFF


@dataclass
class ArgKeyword:
    value: str   # RND, ALL, RAMP и т.д.


@dataclass
class ArgDuration:
    bars: float  # > 0 = bars, < 0 = секунды


@dataclass
class ArgArray:
    values: List[float]


@dataclass
class ArgStr:
    value: str


@dataclass
class ArgRamp:
    spec: RampSpec


@dataclass
class ArgExplRange:
    spec: ExplicitRange


_KNOWN_KEYWORDS = {"RND", "ALL", "RAMP"}


def parse_args(tokens: list) -> List[Any]:
    """Преобразует список строк-токенов в список типизированных аргументов.

    Обрабатывает многотокенные конструкции (range + easing + duration)
    итеративно, поглощая нужное количество токенов.
    """
    result = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]

        # Flag: ON / OFF
        if tok.upper() in ("ON", "OFF"):
            result.append(ArgFlag(tok.upper() == "ON"))
            i += 1
            continue

        # Keyword: RND, ALL, RAMP
        if tok.upper() in _KNOWN_KEYWORDS:
            result.append(ArgKeyword(tok.upper()))
            i += 1
            continue

        # Time / Duration
        if is_time_token(tok):
            result.append(ArgDuration(parse_bars(tok)))
            i += 1
            continue

        # Array: [3,2,6,1]
        m = _ARRAY_RE.match(tok)
        if m:
            raw = m.group(1)
            try:
                vals = [float(x.strip()) for x in raw.split(",") if x.strip()]
                result.append(ArgArray(vals))
            except ValueError:
                result.append(ArgStr(tok))
            i += 1
            continue

        # Range: 1..100 ...
        m = _RANGE_RE.match(tok)
        if m:
            start_s, end_s = m.group(1), m.group(2)
            rest = tokens[i + 1:]
            spec, consumed = parse_range(start_s, end_s, rest)
            if isinstance(spec, RampSpec):
                result.append(ArgRamp(spec))
            else:
                result.append(ArgExplRange(spec))
            i += 1 + consumed
            continue

        # Number
        if _NUMBER_RE.match(tok):
            result.append(ArgNumber(float(tok)))
            i += 1
            continue

        # Строка (quoted или bare)
        result.append(ArgStr(tok.strip('"')))
        i += 1

    return result
