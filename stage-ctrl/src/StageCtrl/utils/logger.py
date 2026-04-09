import sys

_LEVELS = {"DEBUG": 0, "INFO": 1, "ERROR": 2}


class Logger:
    def __init__(self, enabled: bool, level: str):
        self._enabled = enabled
        self._level = _LEVELS.get(level.upper(), 2)

    def debug(self, msg: str):
        self._write("DEBUG", msg)

    def info(self, msg: str):
        self._write("INFO", msg)

    def error(self, msg: str):
        self._write("ERROR", msg)

    def _write(self, level: str, msg: str):
        if not self._enabled:
            return
        if _LEVELS.get(level, 0) < self._level:
            return
        # Ableton читает stdout в Log.txt при запуске как Remote Script
        sys.stdout.write(f"[StageCtrl][{level}] {msg}\n")
        sys.stdout.flush()
