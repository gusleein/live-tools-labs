"""TargetParser: разбор адреса канала и клипа из одного DSL-токена.

Примеры токенов:
  "KICK"              channel: name=KICK, group_idx=1
  "KICK">2            channel: name=KICK, group_idx=2
  "KICK"#all          channel: name=KICK, all_in_group=True
  "KICK*"             channel: glob=KICK*
  ALL                 channel: all=True
  #3                  channel: global_idx=3 (0-based)

  "KICK":5            channel + clip: scene_idx=5
  "KICK":@            channel + clip: playing=True
  "KICK"/"name"       channel + clip: clip_name="name"
  "KICK"/"bass*"      channel + clip: clip_glob="bass*"
  "KICK"/"bass*":2    channel + clip: clip_glob + clip_nth=2

Возвращает (ChannelSpec, ClipSpec | None).
"""

import re
from dataclasses import dataclass, field
from typing import Optional

_QUOTED_RE = re.compile(r'^"([^"]*)"(.*)$')
_GLOBAL_IDX_RE = re.compile(r'^#(\d+)$')
_GROUP_IDX_RE = re.compile(r'^>(\d+)$')


@dataclass
class ChannelSpec:
    all: bool = False
    global_idx: Optional[int] = None
    name: Optional[str] = None
    glob: Optional[str] = None
    group_idx: int = 1
    all_in_group: bool = False


@dataclass
class ClipSpec:
    scene_idx: Optional[int] = None
    playing: bool = False
    clip_name: Optional[str] = None
    clip_glob: Optional[str] = None
    clip_nth: Optional[int] = None


def is_target_token(token: str) -> bool:
    """True если токен выглядит как адрес канала."""
    t = token.strip()
    if t.upper() == "ALL":
        return True
    if t.startswith("#") and t != "#all":
        return _GLOBAL_IDX_RE.match(t) is not None
    if t.startswith('"'):
        return True
    return False


def parse_target(token: str):
    """Разбирает токен адреса. Возвращает (ChannelSpec, ClipSpec | None)."""
    token = token.strip()

    if token.upper() == "ALL":
        return ChannelSpec(all=True), None

    if token.startswith("#") and token[1:].isdigit():
        return ChannelSpec(global_idx=int(token[1:])), None

    if token.startswith('"'):
        return _parse_quoted_target(token)

    raise ValueError(f"Cannot parse target: {token!r}")


def _parse_quoted_target(token: str):
    m = _QUOTED_RE.match(token)
    if not m:
        raise ValueError(f"Malformed quoted target: {token!r}")

    name_or_glob = m.group(1)
    rest = m.group(2)

    channel = ChannelSpec()
    if "*" in name_or_glob or "?" in name_or_glob:
        channel.glob = name_or_glob
    else:
        channel.name = name_or_glob

    # Разбираем остаток: >N, #all, :N, :@, /"clip"...
    clip = None
    i = 0
    while i < len(rest):
        c = rest[i]

        if c == ">" and i + 1 < len(rest):
            # >N — группа по номеру
            j = i + 1
            while j < len(rest) and rest[j].isdigit():
                j += 1
            channel.group_idx = int(rest[i + 1:j])
            i = j
            continue

        if c == "#" and rest[i:].lower().startswith("#all"):
            channel.all_in_group = True
            i += 4
            continue

        if c == ":":
            # :N или :@
            tail = rest[i + 1:]
            if tail.startswith("@"):
                clip = ClipSpec(playing=True)
                i += 2
            elif tail and (tail[0].isdigit() or tail[0] == "-"):
                j = 1
                while j < len(tail) and tail[j].isdigit():
                    j += 1
                clip = ClipSpec(scene_idx=int(tail[:j]))
                i += 1 + j
            else:
                i += 1
            continue

        if c == "/":
            # /"clip name" or /"glob*":N
            tail = rest[i + 1:]
            clip, consumed = _parse_clip_part(tail)
            i += 1 + consumed
            continue

        i += 1

    return channel, clip


def _parse_clip_part(tail: str):
    """Парсит /"name" или /"glob*" с опциональным :N после."""
    nth = None
    name_or_glob = None

    if tail.startswith('"'):
        m = _QUOTED_RE.match(tail)
        if m:
            name_or_glob = m.group(1)
            rest = m.group(2)
            consumed = len(tail) - len(rest)
            if rest.startswith(":") and len(rest) > 1 and rest[1:].split()[0].isdigit():
                idx_str = rest[1:].split()[0]
                nth = int(idx_str)
                consumed += 1 + len(idx_str)
        else:
            consumed = len(tail)
    else:
        # bare word до пробела или конца
        j = 0
        while j < len(tail) and tail[j] not in (" ", "\t"):
            j += 1
        name_or_glob = tail[:j]
        consumed = j

    if name_or_glob is None:
        return ClipSpec(), 0

    if "*" in name_or_glob or "?" in name_or_glob:
        return ClipSpec(clip_glob=name_or_glob, clip_nth=nth), consumed
    return ClipSpec(clip_name=name_or_glob, clip_nth=nth), consumed
