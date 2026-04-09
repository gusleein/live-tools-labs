"""conftest.py: инжектируем mock модуль ableton до импорта StageCtrl.

Ableton Python API доступен только внутри Ableton.
Для запуска тестов вне Ableton подменяем ableton.* на заглушки.
"""

import sys
from unittest.mock import MagicMock
from types import ModuleType


def _make_mock_module(name: str) -> ModuleType:
    mod = ModuleType(name)
    mod.__path__ = []
    return mod


# Создаём stub-и для ableton.v3 и ableton.v2
_ableton = _make_mock_module("ableton")
_ableton_v3 = _make_mock_module("ableton.v3")
_ableton_v3_cs = _make_mock_module("ableton.v3.control_surface")
_ableton_v2 = _make_mock_module("ableton.v2")
_ableton_v2_base = _make_mock_module("ableton.v2.base")
_ableton_v2_base_task = _make_mock_module("ableton.v2.base.task")


class _MockControlSurface:
    def __init__(self, *a, **k):
        self._tasks = MagicMock()
        self._song_instance = MagicMock()

    def song(self):
        return self._song_instance

    def disconnect(self):
        pass


_ableton_v3_cs.ControlSurface = _MockControlSurface

# Простые заглушки для task
_ableton_v2_base_task.delay = MagicMock(return_value=MagicMock())
_ableton_v2_base_task.loop = MagicMock(return_value=MagicMock())
_ableton_v2_base_task.sequence = MagicMock(return_value=MagicMock())

_ableton_v2_base.task = _ableton_v2_base_task

sys.modules["ableton"] = _ableton
sys.modules["ableton.v3"] = _ableton_v3
sys.modules["ableton.v3.control_surface"] = _ableton_v3_cs
sys.modules["ableton.v2"] = _ableton_v2
sys.modules["ableton.v2.base"] = _ableton_v2_base
sys.modules["ableton.v2.base.task"] = _ableton_v2_base_task
