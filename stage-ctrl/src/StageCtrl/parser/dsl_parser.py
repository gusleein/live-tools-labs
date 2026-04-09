"""DSLParser: разбор строки clip.name в список Statement-ов.

Синтаксис clip.name:
  [LABEL] VERB TARGET ARG1 ARG2 ... ; VERB TARGET ARG1 ARG2 ...

Шаги:
  1. Strip label: всё в [...] в начале отбрасывается
  2. Split по ";" → несколько команд
  3. Токенизация: пробелы как разделители, "..." — один токен с пробелами
  4. Первый токен = VERB (uppercase)
  5. Второй токен — если target_parser.is_target_token() → TARGET
  6. Остаток → arg_parser.parse_args()

Результат — список Statement, готовых к маршрутизации через CommandRouter.
"""

import re
from dataclasses import dataclass, field
from typing import List, Any, Optional

from .target_parser import parse_target, is_target_token, ChannelSpec, ClipSpec
from .arg_parser import parse_args

_LABEL_RE = re.compile(r"^\s*\[[^\]]*\]\s*")

# Compound target: "name">N, "name":N, "name":@, "name"#all, "name"/"clip", "name"/"clip":N
# Правило: кавычки + модификатор без пробела + (опционально) /clip в кавычках или без
_COMPOUND_TARGET = r'"[^"]*"(?:(?:[>#:][^\s"]*)|(?:/(?:"[^"]*"|[^\s"]*)))?'
_TOKEN_RE = re.compile(rf'{_COMPOUND_TARGET}|"[^"]*"|[^\s]+')


@dataclass
class Statement:
    verb: str
    channel: Optional[ChannelSpec]
    clip: Optional[ClipSpec]
    args: List[Any] = field(default_factory=list)
    raw: str = ""


def _tokenize(text: str) -> List[str]:
    """Разбивает строку на токены с учётом строк в кавычках."""
    return _TOKEN_RE.findall(text)


def _strip_label(text: str) -> str:
    return _LABEL_RE.sub("", text)


class DSLParser:

    def __init__(self, log):
        self._log = log

    def parse(self, clip_name: str) -> List[Statement]:
        """Разбирает полное имя клипа. Возвращает список Statement."""
        text = _strip_label(clip_name).strip()
        if not text:
            return []

        statements = []
        for raw_cmd in text.split(";"):
            raw_cmd = raw_cmd.strip()
            if not raw_cmd:
                continue
            stmt = self._parse_one(raw_cmd)
            if stmt is not None:
                statements.append(stmt)

        self._log.debug(f"DSLParser: '{clip_name}' → {len(statements)} statements")
        return statements

    def _parse_one(self, text: str) -> Optional[Statement]:
        tokens = _tokenize(text)
        if not tokens:
            return None

        verb = tokens[0].upper()

        channel = None
        clip = None
        arg_tokens = tokens[1:]

        if arg_tokens and is_target_token(arg_tokens[0]):
            try:
                channel, clip = parse_target(arg_tokens[0])
                arg_tokens = arg_tokens[1:]
            except ValueError as e:
                self._log.error(f"DSLParser: target error in '{text}': {e}")
                return None

        try:
            args = parse_args(arg_tokens)
        except Exception as e:
            self._log.error(f"DSLParser: arg error in '{text}': {e}")
            args = []

        return Statement(verb=verb, channel=channel, clip=clip, args=args, raw=text)
