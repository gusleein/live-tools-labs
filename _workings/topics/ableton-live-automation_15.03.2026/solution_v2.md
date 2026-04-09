# solution_v2: stage-ctrl — полное техническое решение

**Проект:** `stage-ctrl` — Custom Remote Script для Ableton Live 12  
**Задача:** DSL-управление live set через `clip.name`, без внешних контроллеров  
**Стек:** Python (Ableton stdlib), `ableton.v3`, `ableton.v2.base.task`

---

## Архитектура

```
Ableton Engine
    │ property listeners
    ▼
EventLayer          ← фильтрует command clips по "[", регистрирует listeners
    │ clip.name
    ▼
Parser              ← Micro-DSL → list[Statement]
    │ Statement(verb, target, args)
    ▼
CommandRouter       ← VERB → handler lookup
    │
    ▼
Command Handlers    ← вызывают Services
    │
    ▼
Services            ← инкапсулируют Live API
    │
    ▼
Live API            ← song.tempo, track.mute, ...

        ↕ для временных операций
    TaskScheduler   ← ableton.v2.base.task (delay, loop, sequence)
    Animator        ← ramp/step с easing поверх TaskScheduler
```

---

## Структура проекта

```
live-tools-lab/
└── stage-ctrl/
    ├── src/
    │   └── StageCtrl/              ← деплоится в User Library
    │       ├── __init__.py         ← create_instance
    │       ├── core.py             ← LiveControl(ControlSurface)
    │       ├── config.py           ← константы
    │       ├── parser/
    │       │   ├── __init__.py
    │       │   ├── lexer.py        ← токенизация
    │       │   ├── arg_parser.py   ← типизация аргументов
    │       │   └── dsl_parser.py   ← Statement builder
    │       ├── routing/
    │       │   ├── __init__.py
    │       │   └── router.py       ← CommandRouter
    │       ├── commands/
    │       │   ├── __init__.py
    │       │   ├── registry.py     ← @command decorator
    │       │   ├── transport.py    ← STOP, SCENE, LAUNCH
    │       │   ├── tempo.py        ← BPM
    │       │   ├── mixer.py        ← MUTE, SOLO, VOLUME, SEND
    │       │   ├── device.py       ← DEV
    │       │   └── loop_cmd.py     ← LOOP
    │       ├── services/
    │       │   ├── __init__.py
    │       │   ├── tempo_service.py
    │       │   ├── mixer_service.py
    │       │   ├── transport_service.py
    │       │   └── device_service.py
    │       └── utils/
    │           ├── __init__.py
    │           ├── channel_map.py
    │           ├── clip_map.py
    │           ├── device_map.py
    │           ├── resolvers.py    ← ChannelResolver, ClipResolver, ReturnResolver
    │           ├── time_parser.py
    │           ├── range_parser.py
    │           ├── easing.py
    │           ├── animator.py
    │           ├── normalizer.py
    │           ├── glob_matcher.py
    │           ├── listener_registry.py
    │           └── logger.py
    ├── tests/
    │   ├── fixtures.py             ← MockSong, MockTrack, MockClip...
    │   ├── test_parser.py
    │   ├── test_resolvers.py
    │   ├── test_services.py
    │   ├── test_easing.py
    │   └── test_time_parser.py
    ├── Makefile
    └── README.md
```

---

## Фаза 1 — Skeleton

### `__init__.py`
```python
from .core import LiveControl

def create_instance(c_instance):
    return LiveControl(c_instance=c_instance)
```

### `core.py`
```python
from ableton.v3.control_surface import ControlSurface
from .utils.logger import Logger
from .config import LOG_ENABLED, LOG_LEVEL

class LiveControl(ControlSurface):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._log = Logger(LOG_ENABLED, LOG_LEVEL)
        self._log.info("StageCtrl loaded")
        self._setup()

    def _setup(self):
        # Phase 2: init maps + listeners
        pass

    def disconnect(self):
        self._log.info("StageCtrl unloaded")
        super().disconnect()
```

### `config.py`
```python
LOG_ENABLED  = True
LOG_LEVEL    = "ERROR"    # "DEBUG" | "INFO" | "ERROR"
SILENT_FAIL  = True       # False = exception на неизвестную команду
```

**Проверка фазы 1:** Ableton видит StageCtrl в списке Control Surfaces, в Log.txt появляется "StageCtrl loaded".

---

## Фаза 2 — Event Layer + Maps

### Инициализация в `core.py`

```python
def _setup(self):
    song = self.song()
    self._registry = ListenerRegistry()
    self._channel_map = ChannelMap(song)
    self._device_maps = {t: DeviceMap(t) for t in song.tracks}

    # Подписка на изменение треков
    self._registry.add(song, "tracks", self._on_tracks_changed)

    # Подписка на все clip slots
    for track in song.tracks:
        for slot in track.clip_slots:
            self._subscribe_slot(slot)

def _subscribe_slot(self, slot):
    handler = self._make_slot_handler(slot)
    self._registry.add(slot, "is_playing", handler)

def _make_slot_handler(self, slot):
    def handler():
        if slot.is_playing and slot.has_clip:
            name = slot.clip.name
            if name.startswith("["):
                self._dispatch(name, slot)
    return handler

def _dispatch(self, clip_name, slot):
    statements = self._parser.parse(clip_name)
    self._router.execute(statements, self.song(), slot)
    if self._config.ONE_SHOT:
        slot.stop()
```

Edge detection: `slot.is_playing == True` → запускаем. Listener срабатывает и при остановке (False) — проверка гарантирует реакцию только на запуск.

**Проверка фазы 2:** command clip с именем `[TEST] STOP` запускает — в лог пишется "dispatching: [TEST] STOP".

---

## Фаза 3 — Parser

### Грамматика

```
clip_name  := "[" label "]" " " stmt_list
stmt_list  := stmt [" ; " stmt ...]
stmt       := verb [" " target] [" " arg ...]
verb       := СЛОВО_В_ВЕРХНЕМ_РЕГИСТРЕ
target     := channel_addr [":" clip_addr]
arg        := number | string | flag | fraction | range | array | keyword
```

### `dsl_parser.py`

```python
@dataclass
class Statement:
    verb: str
    target: Target | None
    args: list

@dataclass
class Target:
    channel: str          # "KICK", "KICK*", "ALL", "#3"
    channel_idx: int      # из "KICK">2 → 2  (дефолт: 1)
    clip: str | int | None  # :5, :@, /"name", /"glob*"
    clip_idx: int         # из /"name":3 → 3 (дефолт: 1)

def parse(clip_name: str) -> list[Statement]:
    body = _strip_label(clip_name)    # срезать "[LABEL] "
    parts = body.split(" ; ")
    return [_parse_stmt(p.strip()) for p in parts]
```

### `arg_parser.py` — детектор типов

```python
def parse_arg(token: str) -> TypedArg:
    if token in ("ON", "OFF"):          return Flag(token == "ON")
    if token == "RND":                  return Keyword("RND")
    if token == "ALL":                  return Keyword("ALL")
    if token.startswith('"'):           return Str(token.strip('"'))
    if token.startswith("["):           return Array(_parse_array(token))
    if ".." in token:                   return _parse_range(token)
    if "/" in token and not token.startswith("/"): return Fraction(_parse_fraction(token))
    if token.endswith("bar"):           return Duration(float(token[:-3]))
    if token.endswith("ms"):           return Duration(float(token[:-2]) / 1000)
    if token.endswith("s"):            return Duration(float(token[:-1]))
    try:                                return Number(float(token))
    except ValueError:                  return Keyword(token)
```

**Проверка фазы 3:** unit тест — `parse("[DROP] STOP ; BPM 145..175 outCubic 4bar")` возвращает 2 Statement.

---

## Фаза 4 — Command Registry

### `registry.py`

```python
_registry: dict[str, Callable] = {}

def command(verb: str):
    def decorator(fn):
        _registry[verb] = fn
        return fn
    return decorator

def get_handler(verb: str) -> Callable | None:
    return _registry.get(verb)
```

### `router.py`

```python
class CommandRouter:
    def execute(self, statements, song, slot):
        for stmt in statements:
            handler = get_handler(stmt.verb)
            if handler is None:
                logger.error(f"Unknown command: {stmt.verb}")
                if not SILENT_FAIL:
                    raise ValueError(f"Unknown command: {stmt.verb}")
                continue
            handler(stmt, song)
```

### Пример команды — `transport.py`

```python
@command("STOP")
def cmd_stop(stmt, song):
    if stmt.target is None:
        song.stop_all_clips()
    else:
        slots = ClipResolver.resolve(song, stmt.target)
        for slot in slots:
            slot.stop()

@command("SCENE")
def cmd_scene(stmt, song):
    arg = stmt.args[0]
    if isinstance(arg, Number):
        song.scenes[int(arg.value)].fire()
    elif isinstance(arg, Str):
        scene = next((s for s in song.scenes if s.name == arg.value), None)
        if scene:
            scene.fire()
```

---

## Фаза 5 — Services

Каждый сервис — модуль со stateless функциями. Принимают `song` как аргумент.

### `tempo_service.py`

```python
def set_bpm(song, value: float):
    song.tempo = max(60.0, min(200.0, value))

def ramp_bpm(song, animator, start, end, easing, duration_bars):
    def apply(value):
        song.tempo = value
    animator.ramp(
        target="song.tempo",
        start=start, end=end,
        easing=easing, duration_bars=duration_bars,
        callback=apply
    )
```

### `mixer_service.py`

```python
def mute(tracks: list, on: bool):
    for track in tracks:
        track.mute = on

def set_volume(tracks, value_or_ramp, animator):
    for track in tracks:
        param = track.mixer_device.volume
        if isinstance(value_or_ramp, RampSpec):
            _ramp_param(animator, track.name + ".vol", param, value_or_ramp)
        else:
            param.value = ValueNormalizer.normalize(value_or_ramp, param)

def set_send(tracks, return_idx, value_or_ramp, animator):
    for track in tracks:
        param = track.mixer_device.sends[return_idx]
        # аналогично volume
```

### `device_service.py`

```python
def toggle(device_map, device_target, on: bool):
    device = device_map.find(device_target.name, device_target.idx)
    if device:
        device.is_active = on

def set_param(device_map, device_target, param_name, value_or_ramp, animator):
    device = device_map.find(device_target.name, device_target.idx)
    if not device:
        return
    param = DeviceMap.find_param(device, param_name)
    if not param:
        return
    if isinstance(value_or_ramp, RampSpec):
        _ramp_param(animator, device.name + param.name, param, value_or_ramp)
    elif isinstance(value_or_ramp, Keyword) and value_or_ramp.value == "RND":
        param.value = random.uniform(param.min, param.max)
    else:
        param.value = ValueNormalizer.normalize(value_or_ramp, param)
```

---

## Фаза 6 — Utils ключевые реализации

### `easing.py` (фрагмент)

```python
import math

def ease(t: float, fn: str) -> float:
    t = max(0.0, min(1.0, t))
    if fn == "linear":       return t
    if fn == "inQuad":       return t * t
    if fn == "outQuad":      return 1 - (1 - t) ** 2
    if fn == "inOutQuad":    return 2*t*t if t < 0.5 else 1 - (-2*t+2)**2 / 2
    if fn == "inCubic":      return t ** 3
    if fn == "outCubic":     return 1 - (1 - t) ** 3
    if fn == "inExpo":       return 0 if t == 0 else 2 ** (10*t - 10)
    if fn == "outExpo":      return 1 if t == 1 else 1 - 2 ** (-10*t)
    if fn == "inSine":       return 1 - math.cos(t * math.pi / 2)
    if fn == "outSine":      return math.sin(t * math.pi / 2)
    # ... остальные 14 функций
    return t
```

### `animator.py`

```python
class Animator:
    def __init__(self, tasks):
        self._tasks = tasks
        self._running: dict[str, task.Task] = {}

    def ramp(self, target, start, end, easing, duration_bars, callback):
        self.cancel(target)
        elapsed = [0.0]
        tick_interval = 0.05  # секунды

        def tick():
            elapsed[0] += tick_interval
            duration_sec = _bars_to_sec(duration_bars)
            t = min(elapsed[0] / duration_sec, 1.0)
            value = start + (end - start) * ease(t, easing)
            callback(value)
            if t >= 1.0:
                self.cancel(target)

        t = self._tasks.add(task.loop(tick_interval, tick))
        self._running[target] = t

    def cancel(self, target):
        if target in self._running:
            self._running.pop(target).kill()

    def cancel_all(self):
        for t in self._running.values():
            t.kill()
        self._running.clear()
```

### `channel_map.py`

```python
class ChannelMap:
    def __init__(self, song):
        self._song = song
        self._build()

    def _build(self):
        self._by_name = {}   # name → {"ordered": [...], "by_global_idx": {...}}
        self._all = list(self._song.tracks)

        for idx, track in enumerate(self._song.tracks):
            name = track.name
            if name not in self._by_name:
                self._by_name[name] = {"ordered": [], "by_global_idx": {}}
            self._by_name[name]["ordered"].append(track)
            self._by_name[name]["by_global_idx"][idx] = track

    def rebuild(self):
        self._build()

    def resolve(self, target_str) -> list:
        # "ALL" → all
        if target_str == "ALL":
            return list(self._all)
        # "#N" → by global index
        if target_str.startswith("#"):
            idx = int(target_str[1:]) - 1
            return [self._all[idx]] if idx < len(self._all) else []
        # "KICK"#all
        if "#all" in target_str:
            name = target_str.replace("#all", "").strip('"')
            return list(self._by_name.get(name, {}).get("ordered", []))
        # "KICK">N
        if ">" in target_str:
            name, n = target_str.split(">")
            name = name.strip('"')
            n = int(n) - 1
            ordered = self._by_name.get(name, {}).get("ordered", [])
            return [ordered[n]] if n < len(ordered) else []
        # "KICK*" glob
        if "*" in target_str:
            pattern = target_str.strip('"')
            return [t for name, data in self._by_name.items()
                    if GlobMatcher.match(pattern, name)
                    for t in data["ordered"]]
        # "KICK" → первый
        name = target_str.strip('"')
        ordered = self._by_name.get(name, {}).get("ordered", [])
        return [ordered[0]] if ordered else []
```

---

## Фаза 7 — Makefile

```makefile
SCRIPT_NAME = StageCtrl
USER_LIBRARY = $(HOME)/Music/Ableton/User Library/Remote Scripts
SRC          = src/$(SCRIPT_NAME)
DEST         = $(USER_LIBRARY)/$(SCRIPT_NAME)
LOG_PATH     = $(HOME)/Library/Preferences/Ableton/Live*/Log.txt

.PHONY: install uninstall watch test lint clean log

install:
	rsync -av --delete $(SRC)/ "$(DEST)/"
	@echo "→ deployed to $(DEST)"

uninstall:
	rm -rf "$(DEST)"

watch:
	fswatch -o $(SRC) | xargs -n1 -I{} make install

test:
	python -m pytest tests/ -v

lint:
	python -m flake8 $(SRC)/

clean:
	find . -name "*.pyc" -delete
	find . -name "__pycache__" -type d -exec rm -rf {} +

log:
	tail -f $(LOG_PATH)
```

---

## Порядок реализации

| Фаза | Что делаем | Проверка |
|------|-----------|----------|
| 1 | Skeleton, config, logger | "StageCtrl loaded" в Log.txt |
| 2 | ChannelMap, ListenerRegistry, EventLayer | command clip запускает — лог пишет имя |
| 3 | Parser, ArgParser | unit тесты парсера без Ableton |
| 4 | CommandRouter, Registry, STOP/SCENE | `[X] STOP` останавливает клипы |
| 5a | TempoService + BPM команды | `[X] BPM 165` меняет темп |
| 5b | MixerService + MUTE/VOLUME/SEND | `[X] MUTE "KICK" ON` работает |
| 5c | DeviceService + DEV | `[X] DEV "KICK" "Saturator" ON` |
| 6 | Animator + EasingLibrary | `[X] BPM 145..175 outCubic 8bar` |
| 7 | LOOP команда | `[X] LOOP 1/4,4 ; MUTE "KICK" ON` |
