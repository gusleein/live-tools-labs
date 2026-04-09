import re


def glob_to_regex(pattern: str) -> re.Pattern:
    """Превращает glob (foo*, *bass*) в скомпилированное регулярное выражение.
    Поддерживаемые метасимволы: * (любая подстрока), ? (один символ).
    """
    escaped = re.escape(pattern)
    regex_str = escaped.replace(r"\*", ".*").replace(r"\?", ".")
    return re.compile(f"^{regex_str}$", re.IGNORECASE)


def matches(name: str, pattern: str) -> bool:
    """True если name соответствует glob pattern."""
    return bool(glob_to_regex(pattern).match(name))


def filter_by_glob(names, pattern: str):
    """Фильтрует список строк по glob. Возвращает список совпадений."""
    rx = glob_to_regex(pattern)
    return [n for n in names if rx.match(n)]
