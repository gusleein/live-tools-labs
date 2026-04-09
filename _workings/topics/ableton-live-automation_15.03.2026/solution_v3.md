# solution_v3: stage-ctrl — полный код с описанием архитектуры

**Изменения от v2:** `LiveControl` переименован в `StageCtrl`. Весь код покрыт подробными комментариями с объяснением бизнес-логики и связей между компонентами.

---

## Как читать этот документ

Код устроен как луковица: каждый слой знает только о слое ниже.

```
StageCtrl (ControlSurface)   ← точка входа, оркестрирует всё
    EventLayer               ← слушает Ableton, фильтрует command clips
    Parser                   ← текст clip.name → структурированные команды
    CommandRouter            ← маршрутизирует команды к хендлерам
    Commands                 ← хендлеры знают о Services, не об Ableton напрямую
    Services                 ← вся логика работы с Live API
    Utils                    ← инфраструктура: поиск, время, анимация
```

Services не знают о Parser. Parser не знает о Services. Это позволяет менять каждый слой независимо — например, заменить текстовый DSL на MIDI CC команды, не трогая Services.

---

## `config.py`

```python
# config.py
#
# Единая точка конфигурации. Все флаги здесь, не разбросаны по коду.
# При отладке — меняем здесь, не ищем по всем файлам.

# Включить/выключить запись в Ableton Log.txt
# Log.txt находится в ~/Library/Preferences/Ableton/Live X.X.X/Log.txt
# Читать через: make log (tail -f)
LOG_ENABLED = True

# Уровень детализации логов:
#   DEBUG  — всё: разбор каждого аргумента, каждый lookup в ChannelMap
#   INFO   — запуск команд, инициализация, перестройка карт
#   ERROR  — только ошибки и неизвестные команды
LOG_LEVEL = "ERROR"

# Поведение при неизвестной команде (VERB не найден в реестре):
#   True  — записать в лог, продолжить выполнение остальных команд в цепочке
#   False — выбросить исключение (удобно при разработке, опасно на сцене)
SILENT_FAIL = True
```

---

## `__init__.py`

```python
# __init__.py
#
# Ableton ищет в папке Remote Script файл __init__.py и вызывает create_instance().
# Это единственный контракт с платформой — остальное наша архитектура.
#
# Ableton передаёт c_instance — объект управления Control Surface.
# Мы передаём его в StageCtrl через keyword argument (требование ableton.v3 API).

from .core import StageCtrl

def create_instance(c_instance):
    return StageCtrl(c_instance=c_instance)
```

---

## `core.py`

```python
# core.py
#
# StageCtrl — главный класс, точка входа и оркестратор.
# Наследует ControlSurface из ableton.v3 — это обязательный базовый класс
# для любого Remote Script. Он предоставляет:
#   - self.song()       → объект Song (корень Live Object Model)
#   - self._tasks       → планировщик задач (аналог setTimeout)
#   - lifecycle hooks   → __init__ при загрузке, disconnect() при выгрузке
#
# StageCtrl не содержит бизнес-логики — только инициализация и склейка компонентов.

from ableton.v3.control_surface import ControlSurface

from .config import LOG_ENABLED, LOG_LEVEL, SILENT_FAIL
from .utils.logger import Logger
from .utils.listener_registry import ListenerRegistry
from .utils.channel_map import ChannelMap
from .utils.clip_map import ClipMap
from .utils.device_map import DeviceMap
from .utils.animator import Animator
from .parser.dsl_parser import DSLParser
from .routing.router import CommandRouter


class StageCtrl(ControlSurface):

    def __init__(self, *a, **k):
        super().__init__(*a, **k)

        # Logger — первое что инициализируем, чтобы логировать всё остальное
        self._log = Logger(LOG_ENABLED, LOG_LEVEL)
        self._log.info("StageCtrl: initializing")

        # ListenerRegistry хранит все подписки на события Ableton.
        # Проблема без него: если при disconnect() мы не снимем listener,
        # Ableton продолжит вызывать callback на объект который уже уничтожен → краш.
        # Registry решает это централизованно: один вызов remove_all() в disconnect().
        self._registry = ListenerRegistry(self._log)

        # Animator управляет плавными изменениями параметров во времени.
        # Использует self._tasks (планировщик Ableton) — единственный способ
        # делать отложенные операции без блокировки главного треда.
        self._animator = Animator(self._tasks, self.song, self._log)

        # Parser переводит текст clip.name в структурированные команды.
        # Создаём один экземпляр — он stateless, переиспользуется для каждого клипа.
        self._parser = DSLParser(self._log)

        # CommandRouter связывает VERB (текстовое имя команды) с хендлером.
        # Принимает все утилиты которые могут понадобиться хендлерам.
        self._router = CommandRouter(
            song_provider=self.song,
            animator=self._animator,
            log=self._log,
            silent_fail=SILENT_FAIL,
        )

        # Инициализируем карты и подписки
        self._setup()
        self._log.info("StageCtrl: ready")

    def _setup(self):
        """
        Строим карты структуры проекта и подписываемся на события.

        Карты (ChannelMap, ClipMap, DeviceMap) — это кэши структуры Live сета.
        Вместо поиска по song.tracks каждый раз при выполнении команды,
        мы строим индексы при старте и обновляем их при изменениях.
        Это критично для производительности: команды выполняются в реальном времени
        на сцене, любая задержка недопустима.
        """
        song = self.song()

        # ChannelMap индексирует все треки по имени.
        # Пример: {"KICK": {"ordered": [t1, t2], "by_global_idx": {0: t1, 3: t2}}}
        # Позволяет за O(1) найти все каналы "KICK" или первый "KICK".
        self._channel_map = ChannelMap(song, self._log)

        # DeviceMap — per-channel индекс устройств (уровни 1 и 2).
        # Создаём для каждого трека при старте.
        self._device_maps = {
            track: DeviceMap(track, self._log)
            for track in song.tracks
        }

        # Подписываемся на изменение списка треков.
        # Если пользователь добавит трек во время сессии — перестроим карты.
        self._registry.add(song, "tracks", self._on_tracks_changed)

        # Подписываемся на все clip slots.
        # Именно здесь мы узнаём о запуске клипов.
        for track in song.tracks:
            self._subscribe_track_slots(track)

    def _subscribe_track_slots(self, track):
        """
        Для каждого слота на треке регистрируем listener на is_playing.

        Почему is_playing, а не is_triggered?
          is_triggered срабатывает когда пользователь кликнул, но клип ещё ждёт
          quantization. is_playing срабатывает когда клип реально начал играть.
          Нам нужен именно момент реального старта — команды должны выполняться
          синхронно с музыкой, не раньше.

        Почему closure (_make_slot_handler)?
          Listener — это просто функция без аргументов. Нам нужно знать
          какой конкретно slot сработал. Closure захватывает ссылку на slot.
          Альтернатива — lambda, но closure читается понятнее.
        """
        for slot in track.clip_slots:
            handler = self._make_slot_handler(slot)
            self._registry.add(slot, "is_playing", handler)

    def _make_slot_handler(self, slot):
        """
        Фабрика handler-ов для clip slots.

        Edge detection: listener срабатывает и при запуске (False→True)
        и при остановке (True→False). Проверяем slot.is_playing == True
        чтобы реагировать только на запуск.

        Конвенция command clip: имя начинается с "[".
        Обычные клипы (музыкальный контент) игнорируются.
        """
        def handler():
            # Реагируем только на запуск, не остановку
            if not slot.is_playing:
                return
            # Слот может играть без клипа (редкий кейс в Ableton)
            if not slot.has_clip:
                return

            name = slot.clip.name

            # Фильтр command clips: конвенция "[" в начале имени
            if not name.startswith("["):
                return

            self._log.debug(f"Command clip triggered: {name}")
            self._dispatch(name, slot)

        return handler

    def _dispatch(self, clip_name, slot):
        """
        Центральный диспетчер: текст → команды → выполнение.

        Поток:
          clip.name → Parser → list[Statement] → CommandRouter → Services → Live API

        После выполнения останавливаем клип (one-shot поведение):
          Клип-команда — это кнопка, не музыкальный контент.
          После нажатия кнопка не должна "гореть" (оставаться в playing state).
          Следующий клик должен снова вызвать команду.
          Если не останавливать — клип лупит тишину, повторный клик = stop, не execute.
        """
        try:
            statements = self._parser.parse(clip_name)
            self._router.execute(statements, self._channel_map, self._device_maps)
        except Exception as e:
            self._log.error(f"Dispatch error for '{clip_name}': {e}")
        finally:
            # one-shot: останавливаем клип после выполнения
            # используем finally чтобы останавливать даже при ошибке
            slot.stop()

    def _on_tracks_changed(self):
        """
        Перестройка карт при изменении списка треков.

        Вызывается когда пользователь добавляет/удаляет трек.
        Нужно:
          1. Снять listeners со старых слотов (иначе callbacks на мёртвые объекты)
          2. Перестроить ChannelMap и DeviceMap
          3. Подписаться на новые слоты
        """
        self._log.info("Tracks changed — rebuilding maps")
        song = self.song()

        # Снимаем все listeners кроме tracks_listener (он нужен нам снова)
        self._registry.remove_slot_listeners()

        # Перестраиваем карты
        self._channel_map.rebuild()
        self._device_maps = {
            track: DeviceMap(track, self._log)
            for track in song.tracks
        }

        # Подписываемся заново на все слоты
        for track in song.tracks:
            self._subscribe_track_slots(track)

    def disconnect(self):
        """
        Вызывается при выгрузке Remote Script (закрытие сета, смена Control Surface).

        Обязательно:
          1. Отменить все активные анимации (иначе task callbacks на мёртвый объект)
          2. Снять все listeners (иначе callbacks на мёртвые объекты)
          3. Вызвать super().disconnect() — платформенный cleanup
        """
        self._log.info("StageCtrl: disconnecting")
        self._animator.cancel_all()
        self._registry.remove_all()
        super().disconnect()
```

---

## `utils/listener_registry.py`

```python
# utils/listener_registry.py
#
# Проблема которую решает этот класс:
#
# Ableton property listeners — это просто callable объекты в памяти.
# Чтобы снять listener, нужна ТОЧНАЯ та же ссылка что использовалась при add_listener.
# Если мы создаём lambda/closure при регистрации, нужно её где-то хранить.
#
# ListenerRegistry — это словарь: (объект, свойство) → список callbacks.
# При disconnect() проходит по всем записям и снимает каждый listener.
#
# Аналог в Angular: Subscription.unsubscribe() / takeUntilDestroyed()

class ListenerRegistry:
    def __init__(self, log):
        self._log = log
        # Структура: [(obj, add_method_name, remove_method_name, callback), ...]
        self._listeners = []

    def add(self, obj, prop, callback):
        """
        Регистрирует listener и сохраняет ссылку для последующего снятия.

        В Ableton API:
          add_listener:    obj.add_{prop}_listener(callback)
          remove_listener: obj.remove_{prop}_listener(callback)
          check:           obj.{prop}_has_listener(callback)
        """
        add_fn = getattr(obj, f"add_{prop}_listener", None)
        remove_fn = getattr(obj, f"remove_{prop}_listener", None)
        has_fn = getattr(obj, f"{prop}_has_listener", None)

        if add_fn is None:
            self._log.error(f"No listener support for {prop} on {obj}")
            return

        # Не регистрируем дважды — защита от повторных вызовов _setup
        if has_fn and has_fn(callback):
            return

        add_fn(callback)
        self._listeners.append((obj, remove_fn, callback))

    def remove_all(self):
        """Снимает все зарегистрированные listeners. Вызывается в disconnect()."""
        for obj, remove_fn, callback in self._listeners:
            try:
                if remove_fn:
                    remove_fn(callback)
            except Exception:
                pass  # объект мог быть уже удалён из сета
        self._listeners.clear()

    def remove_slot_listeners(self):
        """
        Снимает только listeners на ClipSlots (не глобальные).
        Нужно при перестройке треков — сохраняем tracks_listener, снимаем слоты.
        """
        from Live.ClipSlot import ClipSlot  # type: ignore
        survivors = []
        for obj, remove_fn, callback in self._listeners:
            if isinstance(obj, ClipSlot):
                try:
                    if remove_fn:
                        remove_fn(callback)
                except Exception:
                    pass
            else:
                survivors.append((obj, remove_fn, callback))
        self._listeners = survivors
```

---

## `utils/channel_map.py`

```python
# utils/channel_map.py
#
# ChannelMap — индекс каналов (треков) всего проекта.
#
# Зачем нужен:
#   При каждой команде нам нужно найти трек(и) по имени/паттерну.
#   Наивный подход: for track in song.tracks: if track.name == "KICK": ...
#   Это O(N) на каждую команду. При MUTE ALL — O(N²).
#   ChannelMap даёт O(1) поиск по имени после одноразового O(N) построения.
#
# Структура данных:
#   _by_name["KICK"] = {
#       "ordered": [track_at_pos_0, track_at_pos_3],  # порядок = позиция в сете
#       "by_global_idx": {0: track_at_pos_0, 3: track_at_pos_3}
#   }
#
# "ordered" vs "by_global_idx":
#   "ordered"        — для "KICK">2 (второй KICK), "KICK"#all (все KICK по порядку)
#   "by_global_idx"  — для #3 (третий трек в сете абсолютно)
#
# Почему не sorted dict?
#   ordered уже отсортирован по позиции в сете (мы строим его итерацией по song.tracks)

from .glob_matcher import GlobMatcher

class ChannelMap:
    def __init__(self, song, log):
        self._song = song
        self._log = log
        self._build()

    def _build(self):
        self._by_name = {}
        self._all = list(self._song.tracks)
        self._glob_cache = {}  # кэш glob-запросов, инвалидируется при rebuild

        for global_idx, track in enumerate(self._song.tracks):
            name = track.name
            if name not in self._by_name:
                self._by_name[name] = {"ordered": [], "by_global_idx": {}}
            self._by_name[name]["ordered"].append(track)
            self._by_name[name]["by_global_idx"][global_idx] = track

        self._log.debug(f"ChannelMap built: {len(self._all)} tracks, {len(self._by_name)} unique names")

    def rebuild(self):
        """Перестройка при изменении списка треков."""
        self._glob_cache.clear()
        self._build()

    def resolve(self, target_str: str) -> list:
        """
        Возвращает list[Track] для данной строки адресации.
        Всегда возвращает список — вызывающий код не различает "один" и "много".

        Порядок проверок важен — от конкретного к общему.
        """
        target_str = target_str.strip()

        # "ALL" — все треки в порядке позиции в сете
        if target_str == "ALL":
            return list(self._all)

        # "#N" — по абсолютному глобальному индексу (1-indexed для пользователя)
        if target_str.startswith("#"):
            idx = int(target_str[1:]) - 1
            return [self._all[idx]] if 0 <= idx < len(self._all) else []

        # "KICK"#all — все каналы с именем точно "KICK" в порядке позиции
        if "#all" in target_str:
            name = target_str.replace("#all", "").strip('"')
            return list(self._by_name.get(name, {}).get("ordered", []))

        # "KICK">N — N-й канал среди всех с именем "KICK" (1-indexed)
        if ">" in target_str:
            name, n_str = target_str.split(">", 1)
            name = name.strip('"')
            n = int(n_str) - 1
            ordered = self._by_name.get(name, {}).get("ordered", [])
            return [ordered[n]] if 0 <= n < len(ordered) else []

        # "KICK*" — glob паттерн по именам каналов
        if "*" in target_str:
            pattern = target_str.strip('"')
            if pattern not in self._glob_cache:
                result = []
                for name, data in self._by_name.items():
                    if GlobMatcher.match(pattern, name):
                        result.extend(data["ordered"])
                self._glob_cache[pattern] = result
            return list(self._glob_cache[pattern])

        # "KICK" — первый канал с таким именем (дефолт, без ошибки при дубликатах)
        name = target_str.strip('"')
        ordered = self._by_name.get(name, {}).get("ordered", [])
        return [ordered[0]] if ordered else []
```

---

## `parser/dsl_parser.py`

```python
# parser/dsl_parser.py
#
# DSLParser — переводит текст clip.name в список Statement объектов.
#
# Почему отдельный слой?
#   Parser ничего не знает о Live API, ChannelMap, Services.
#   Он работает только со строками и возвращает dataclass-ы.
#   Это позволяет тестировать парсер без Ableton — чистые unit тесты.
#
# Поток парсинга:
#   "[DROP] STOP ; BPM 145..175 outCubic 4bar"
#     → strip label → "STOP ; BPM 145..175 outCubic 4bar"
#     → split by " ; " → ["STOP", "BPM 145..175 outCubic 4bar"]
#     → parse each → [Statement("STOP", None, []), Statement("BPM", None, [RampSpec(...)])]

from dataclasses import dataclass, field
from .arg_parser import ArgParser, TypedArg
from .target_parser import TargetParser, Target


@dataclass
class Statement:
    verb: str              # "STOP", "BPM", "MUTE", "DEV"...
    target: "Target | None"  # None если команда не требует адресации (BPM, STOP ALL)
    args: list             # типизированные аргументы


class DSLParser:
    def __init__(self, log):
        self._log = log
        self._arg_parser = ArgParser(log)
        self._target_parser = TargetParser(log)

    def parse(self, clip_name: str) -> list:
        """
        Точка входа. Принимает полное имя клипа, возвращает список Statement.

        Возвращает [] при ошибке парсинга — CommandRouter обработает пустой список.
        """
        try:
            body = self._strip_label(clip_name)
            parts = [p.strip() for p in body.split(" ; ") if p.strip()]
            return [self._parse_stmt(p) for p in parts]
        except Exception as e:
            self._log.error(f"Parse error for '{clip_name}': {e}")
            return []

    def _strip_label(self, clip_name: str) -> str:
        """
        Срезает LABEL в начале: "[DROP] STOP" → "STOP"

        LABEL используется только для читаемости в Session View.
        Парсер его игнорирует. Наличие "[" в начале — это и есть
        маркер command clip (проверяется в EventLayer до вызова парсера).
        """
        close = clip_name.find("]")
        if close == -1:
            return clip_name  # нет закрывающей скобки — вся строка это команды
        return clip_name[close + 1:].strip()

    def _parse_stmt(self, stmt_str: str) -> Statement:
        """
        Парсит один STMT: "MUTE "KICK">2 ON" → Statement("MUTE", Target(...), [Flag(True)])

        Структура STMT: VERB [TARGET] [ARGS...]
        VERB — всегда первый токен, всегда в верхнем регистре.
        TARGET — опционально, начинается с '"' (quoted string) или "#" (index).
        ARGS — всё остальное.
        """
        tokens = self._tokenize(stmt_str)
        if not tokens:
            return Statement(verb="", target=None, args=[])

        verb = tokens[0].upper()
        rest = tokens[1:]

        # Определяем где заканчивается TARGET и начинаются ARGS
        target, arg_tokens = self._target_parser.extract(rest)
        args = [self._arg_parser.parse(t) for t in arg_tokens]

        return Statement(verb=verb, target=target, args=args)

    def _tokenize(self, stmt_str: str) -> list:
        """
        Разбивает строку на токены с учётом кавычек.

        'MUTE "KICK BASS" ON' → ['MUTE', '"KICK BASS"', 'ON']

        Кавычки нужны чтобы имена с пробелами ("Auto Filter") были одним токеном.
        """
        tokens = []
        current = ""
        in_quotes = False

        for char in stmt_str:
            if char == '"':
                in_quotes = not in_quotes
                current += char
            elif char == " " and not in_quotes:
                if current:
                    tokens.append(current)
                    current = ""
            else:
                current += char

        if current:
            tokens.append(current)

        return tokens
```

---

## `utils/animator.py`

```python
# utils/animator.py
#
# Animator — управляет плавными изменениями параметров во времени.
#
# Почему не threading.Thread?
#   Ableton Live — single-threaded приложение (аудио движок).
#   Вызов параметров Live API из отдельного треда вызовет краш или некорректное поведение.
#   Единственный безопасный способ делать что-то "со временем" — task scheduler Ableton.
#
# Как работает task scheduler:
#   self._tasks.add(task.loop(interval_sec, callback))
#   → Ableton вызывает callback каждые interval_sec секунд в главном треде
#   → Аналог setInterval в JS, requestAnimationFrame — всё в одном event loop
#
# Почему _running dict с отменой?
#   Если запустить два ramp на один параметр — они будут конфликтовать.
#   При новой команде на тот же параметр — отменяем предыдущий ramp.
#   Ключ в _running: строка вида "track_name.param_name" — уникальный идентификатор.
#
# Аналог в Angular: switchMap() — отменяет предыдущий Observable при новом значении.

from ableton.v2.base import task
from .easing import EasingLibrary


class Animator:
    # Интервал тика в секундах. 0.05 = 20 FPS для изменений параметров.
    # Достаточно плавно для слуха, не перегружает главный тред.
    TICK_INTERVAL = 0.05

    def __init__(self, tasks, song_provider, log):
        self._tasks = tasks
        self._song_provider = song_provider  # callable → song (нужен для конвертации bars→sec)
        self._log = log
        self._running = {}  # target_key → task

    def ramp(self, target_key: str, start: float, end: float,
             easing: str, duration_bars: float, callback):
        """
        Запускает плавное изменение значения от start до end за duration_bars.

        target_key — уникальный идентификатор цели (напр. "KICK.Saturator.Drive").
                     Используется для отмены предыдущего ramp на тот же параметр.
        callback   — функция(value: float), вызывается на каждом тике.
                     Обычно: lambda v: param.value = normalizer.normalize(v, param)
        """
        # Отменяем предыдущий ramp на этот же параметр
        self.cancel(target_key)

        elapsed = [0.0]  # список чтобы closure могла изменять значение

        def tick():
            elapsed[0] += self.TICK_INTERVAL
            duration_sec = self._bars_to_sec(duration_bars)

            if duration_sec <= 0:
                callback(end)
                self.cancel(target_key)
                return

            # t: нормализованное время 0.0..1.0
            t = min(elapsed[0] / duration_sec, 1.0)

            # ease(t) даёт нелинейное t по выбранной кривой
            eased_t = EasingLibrary.ease(t, easing)

            # Интерполяция: start + (end - start) * eased_t
            value = start + (end - start) * eased_t
            callback(value)

            # Завершение: t достиг 1.0
            if t >= 1.0:
                self.cancel(target_key)

        t = self._tasks.add(task.loop(self.TICK_INTERVAL, tick))
        self._running[target_key] = t

    def step_array(self, target_key: str, values: list,
                   duration_bars: float, callback):
        """
        Шагает по массиву значений за duration_bars.
        Используется для [200, 400, 800, 1600] — равномерный шаг между значениями.
        """
        self.cancel(target_key)
        if not values:
            return

        n = len(values)
        duration_sec = self._bars_to_sec(duration_bars)
        step_sec = duration_sec / n
        idx = [0]

        def tick():
            if idx[0] >= n:
                self.cancel(target_key)
                return
            callback(values[idx[0]])
            idx[0] += 1

        t = self._tasks.add(task.loop(step_sec, tick))
        self._running[target_key] = t

    def cancel(self, target_key: str):
        """Отменяет активный ramp/step для данного параметра."""
        if target_key in self._running:
            try:
                self._running.pop(target_key).kill()
            except Exception:
                pass

    def cancel_all(self):
        """Отменяет все активные анимации. Вызывается при disconnect()."""
        for t in list(self._running.values()):
            try:
                t.kill()
            except Exception:
                pass
        self._running.clear()

    def _bars_to_sec(self, bars: float) -> float:
        """
        Конвертация музыкального времени (бары) в секунды.
        Зависит от текущего BPM — поэтому используем song_provider (callable),
        не кэшируем BPM при старте (он может меняться командами).
        4/4: 1 bar = 4 beats = 4 * (60 / BPM) секунд
        """
        bpm = self._song_provider().tempo
        return bars * 4.0 * (60.0 / bpm)
```

---

## `utils/easing.py`

```python
# utils/easing.py
#
# Реализация CSS easing функций для Python.
# Все функции принимают t ∈ [0.0, 1.0] и возвращают eased_t ∈ [0.0, 1.0].
#
# Почему CSS easing?
#   Это универсальный стандарт для описания кривых перехода.
#   Артист уже знает как выглядит outCubic vs inExpo визуально.
#   Прямое соответствие тому что в CSS animations / After Effects.

import math

class EasingLibrary:
    @staticmethod
    def ease(t: float, fn: str) -> float:
        t = max(0.0, min(1.0, t))
        f = EasingLibrary._FUNCTIONS.get(fn)
        if f is None:
            return t  # linear fallback
        return f(t)

    # Все 24 функции объявлены как статические методы и собраны в словарь.
    # Словарь даёт O(1) lookup по имени строки — без if/elif цепочки.
    _FUNCTIONS = {
        "linear":      lambda t: t,
        "inSine":      lambda t: 1 - math.cos(t * math.pi / 2),
        "outSine":     lambda t: math.sin(t * math.pi / 2),
        "inOutSine":   lambda t: -(math.cos(math.pi * t) - 1) / 2,
        "inQuad":      lambda t: t ** 2,
        "outQuad":     lambda t: 1 - (1 - t) ** 2,
        "inOutQuad":   lambda t: 2*t*t if t < 0.5 else 1 - (-2*t+2)**2/2,
        "inCubic":     lambda t: t ** 3,
        "outCubic":    lambda t: 1 - (1 - t) ** 3,
        "inOutCubic":  lambda t: 4*t*t*t if t < 0.5 else 1 - (-2*t+2)**3/2,
        "inQuart":     lambda t: t ** 4,
        "outQuart":    lambda t: 1 - (1 - t) ** 4,
        "inOutQuart":  lambda t: 8*t*t*t*t if t < 0.5 else 1 - (-2*t+2)**4/2,
        "inExpo":      lambda t: 0 if t == 0 else 2 ** (10*t - 10),
        "outExpo":     lambda t: 1 if t == 1 else 1 - 2 ** (-10*t),
        "inOutExpo":   lambda t: (0 if t == 0 else
                                  1 if t == 1 else
                                  2**(20*t-10)/2 if t < 0.5 else
                                  (2 - 2**(-20*t+10))/2),
        "inCirc":      lambda t: 1 - math.sqrt(1 - t**2),
        "outCirc":     lambda t: math.sqrt(1 - (t - 1)**2),
        "inBack":      lambda t: 2.70158*t*t*t - 1.70158*t*t,
        "outBack":     lambda t: 1 + 2.70158*(t-1)**3 + 1.70158*(t-1)**2,
        "inElastic":   lambda t: (0 if t == 0 else
                                  1 if t == 1 else
                                  -(2**(10*t-10)) * math.sin((t*10-10.75)*2*math.pi/3)),
        "outElastic":  lambda t: (0 if t == 0 else
                                  1 if t == 1 else
                                  2**(-10*t)*math.sin((t*10-0.75)*2*math.pi/3)+1),
        "inBounce":    lambda t: 1 - EasingLibrary._bounce(1 - t),
        "outBounce":   lambda t: EasingLibrary._bounce(t),
    }

    @staticmethod
    def _bounce(t: float) -> float:
        n, d = 7.5625, 2.75
        if t < 1/d:   return n * t * t
        elif t < 2/d: t -= 1.5/d;  return n * t * t + 0.75
        elif t < 2.5/d: t -= 2.25/d; return n * t * t + 0.9375
        else:           t -= 2.625/d; return n * t * t + 0.984375
```

---

## `services/mixer_service.py`

```python
# services/mixer_service.py
#
# MixerService — все операции с микшером: громкость, mute, solo, sends.
#
# Почему stateless функции, а не класс с состоянием?
#   Состояние микшера хранит сам Ableton (Live Object Model).
#   Нам не нужно его дублировать — мы просто читаем и пишем через LOM.
#   Stateless функции проще тестировать: нет конструктора, нет побочных состояний.
#
# Почему принимают list[Track], а не один Track?
#   MUTE "KICK*" ON затрагивает много треков.
#   Хендлер команды резолвит список треков через ChannelMap и передаёт сюда.
#   Service не знает как треки были найдены — это не его ответственность.

from .._utils.normalizer import ValueNormalizer
from .._utils.return_resolver import ReturnResolver


def mute(tracks: list, on: bool):
    """
    Устанавливает mute на список треков.

    track.mute = True  → канал заглушён (не слышен)
    track.mute = False → канал активен

    MUTE ALL ON  → [track1, track2, ...] все получают mute=True
    """
    for track in tracks:
        track.mute = on


def solo(tracks: list, on: bool):
    """
    Solo изолирует трек: все остальные становятся неслышны.

    SOLO ALL OFF → сброс solo со всех (каждый track.solo = False)
    Ableton сам управляет логикой "если один в solo — остальные mute".
    """
    for track in tracks:
        track.solo = on


def set_volume(tracks: list, value_or_ramp, animator, normalizer):
    """
    Устанавливает громкость немедленно или запускает плавный ramp.

    Ableton хранит volume как DeviceParameter с диапазоном 0.0..1.0 (линейный).
    Пользователь указывает 0..100 — normalizer конвертирует.

    track.mixer_device.volume — это DeviceParameter, не float.
    Меняем через .value.
    """
    for track in tracks:
        param = track.mixer_device.volume
        _apply_value_or_ramp(
            target_key=f"{track.name}.volume",
            param=param,
            value_or_ramp=value_or_ramp,
            animator=animator,
            normalizer=normalizer,
        )


def set_send(tracks: list, return_label: str, value_or_ramp,
             song, animator, normalizer):
    """
    Устанавливает уровень посыла (send) на Return трек.

    return_label: "A", "B", "C" → индекс 0, 1, 2 в track.mixer_device.sends[]

    track.mixer_device.sends[] — массив DeviceParameter, по одному на каждый Return трек.
    Порядок соответствует порядку Return треков в сете.
    """
    return_idx = ReturnResolver.label_to_index(return_label)
    if return_idx is None:
        return

    for track in tracks:
        if return_idx >= len(track.mixer_device.sends):
            continue
        param = track.mixer_device.sends[return_idx]
        _apply_value_or_ramp(
            target_key=f"{track.name}.send{return_label}",
            param=param,
            value_or_ramp=value_or_ramp,
            animator=animator,
            normalizer=normalizer,
        )


def _apply_value_or_ramp(target_key, param, value_or_ramp, animator, normalizer):
    """
    Вспомогательная функция: применяет значение или запускает ramp.

    Паттерн используется в volume, send, device param — везде одинаково.
    Вынесено чтобы не дублировать логику.
    """
    from .._parser.arg_parser import RampSpec, Number, ExplicitRange

    if isinstance(value_or_ramp, RampSpec):
        # Плавный ramp: 0..100 outCubic 4bar
        # Конвертируем пользовательские границы в API диапазон
        api_start = normalizer.normalize(value_or_ramp.start, param)
        api_end = normalizer.normalize(value_or_ramp.end, param)

        animator.ramp(
            target_key=target_key,
            start=api_start,
            end=api_end,
            easing=value_or_ramp.easing,
            duration_bars=value_or_ramp.duration_bars,
            callback=lambda v: setattr(param, "value", v),
        )

    elif isinstance(value_or_ramp, ExplicitRange):
        # Шаги: [200, 400, 800] 2bar
        api_values = [normalizer.normalize(v, param) for v in value_or_ramp.values]
        animator.step_array(
            target_key=target_key,
            values=api_values,
            duration_bars=value_or_ramp.duration_bars,
            callback=lambda v: setattr(param, "value", v),
        )

    else:
        # Мгновенное значение
        animator.cancel(target_key)  # отменяем активный ramp если был
        param.value = normalizer.normalize(float(value_or_ramp.value), param)
```

---

## `utils/normalizer.py`

```python
# utils/normalizer.py
#
# ValueNormalizer — конвертация между пользовательскими значениями и API.
#
# Проблема: Ableton хранит параметры в своих диапазонах:
#   Volume: 0.0..1.0 (линейный, где 1.0 = 0 dB)
#   Send:   0.0..1.0
#   BPM:    60.0..200.0 (в реальных BPM — совпадает с пользовательским)
#   Saturator Drive: 0.0..1.0 или другой диапазон — зависит от параметра
#
# Пользователь пишет: VOLUME "KICK" 85  (0..100)
# API ожидает:        param.value = 0.85 (0.0..1.0) если min=0, max=1
#
# Для enum параметров (is_quantized=True):
#   param.value_items = ["LP 12", "HP 12", "BP", ...]  — строки
#   param.value = 2.0  — float индекс
#   Пользователь пишет: DEV "BASS" "Auto Filter" "Filter Type" "BP"

class ValueNormalizer:

    @staticmethod
    def normalize(user_value: float, param) -> float:
        """
        Конвертирует пользовательское значение (0..100) в API диапазон (param.min..param.max).

        Пример: user=85, param.min=0.0, param.max=1.0 → 0.85
        Пример: user=85, param.min=0.0, param.max=200.0 → 170.0
        """
        api_range = param.max - param.min
        if api_range == 0:
            return param.min
        normalized = user_value / 100.0
        return param.min + normalized * api_range

    @staticmethod
    def normalize_direct(value: float, param) -> float:
        """
        Clamp значения в диапазон param без нормализации.
        Используется когда пользователь уже передаёт значение в API диапазоне
        (например BPM: param.min=60, param.max=200, user=145 → 145).
        """
        return max(param.min, min(param.max, value))

    @staticmethod
    def enum_by_name(param, name: str) -> float:
        """
        Конвертирует строковое значение enum параметра в float индекс.

        param.value_items = ["LP 12", "HP 12", "BP"]
        enum_by_name(param, "BP") → 2.0
        """
        items = list(param.value_items)
        if name in items:
            return float(items.index(name))
        # Fuzzy: ищем подстроку
        for i, item in enumerate(items):
            if name.lower() in item.lower():
                return float(i)
        return 0.0

    @staticmethod
    def enum_by_index(param, idx: int) -> float:
        """Конвертирует числовой индекс в float для API."""
        items = list(param.value_items)
        idx = max(0, min(idx, len(items) - 1))
        return float(idx)
```

---

## `tests/fixtures.py`

```python
# tests/fixtures.py
#
# Mock объекты для тестирования без Ableton.
#
# Python передаёт объекты по ссылке. Mock-объекты ведут себя как LOM объекты:
# те же атрибуты, та же структура. Services и Parser работают с ними
# так же как с реальными LOM объектами — duck typing.
#
# Паттерн: тест создаёт MockSong → передаёт в Service → проверяет изменения.
# Ableton не нужен.

class MockDeviceParameter:
    def __init__(self, name, value=0.0, min_=0.0, max_=1.0, quantized=False, items=None):
        self.name = name
        self.value = value
        self.min = min_
        self.max = max_
        self.is_quantized = quantized
        self.value_items = items or []
        self.is_enabled = True


class MockDevice:
    def __init__(self, name, class_name=None, params=None):
        self.name = name
        self.class_name = class_name or name
        self.is_active = True
        self.parameters = params or [
            MockDeviceParameter("Device On", 1.0)
        ]


class MockMixerDevice:
    def __init__(self, sends_count=2):
        self.volume = MockDeviceParameter("Volume", 0.85, 0.0, 1.0)
        self.panning = MockDeviceParameter("Panning", 0.5, -1.0, 1.0)
        self.sends = [MockDeviceParameter(f"Send {chr(65+i)}") for i in range(sends_count)]


class MockClipSlot:
    def __init__(self, has_clip=False, clip_name=""):
        self.has_clip = has_clip
        self.is_playing = False
        self.is_triggered = False
        self.clip = MockClip(clip_name) if has_clip else None

    def stop(self):
        self.is_playing = False


class MockClip:
    def __init__(self, name=""):
        self.name = name
        self.is_playing = False
        self.length = 1.0
        self.looping = True


class MockTrack:
    def __init__(self, name, devices=None, slots_count=8):
        self.name = name
        self.mute = False
        self.solo = False
        self.devices = devices or []
        self.mixer_device = MockMixerDevice()
        self.clip_slots = [MockClipSlot() for _ in range(slots_count)]


class MockSong:
    def __init__(self, tracks=None, return_count=2):
        self.tracks = tracks or []
        self.return_tracks = [MockTrack(f"Return {chr(65+i)}") for i in range(return_count)]
        self.tempo = 145.0
        self.scenes = []
        self.is_playing = False

    def stop_all_clips(self):
        for track in self.tracks:
            for slot in track.clip_slots:
                slot.is_playing = False
```

---

## Порядок реализации (с проверками)

| Фаза | Что | Как проверить |
|------|-----|--------------|
| 1 | Skeleton, config, logger | "StageCtrl loaded" в Log.txt |
| 2 | ListenerRegistry, ChannelMap, EventLayer | `[X] STOP` → лог "dispatching" |
| 3 | Parser + ArgParser | `pytest tests/test_parser.py` без Ableton |
| 4 | CommandRouter, Registry, STOP/SCENE | `[X] STOP` останавливает клипы |
| 5a | TempoService + BPM | `[X] BPM 165` меняет темп |
| 5b | MixerService + MUTE/VOLUME/SEND | `[X] MUTE "KICK" ON` |
| 5c | DeviceMap, DeviceService + DEV | `[X] DEV "KICK" "Saturator" ON` |
| 6 | Animator + EasingLibrary | `[X] BPM 145..175 outCubic 8bar` |
| 7 | ClipMap, LOOP, LAUNCH | `[X] LOOP "BASS":@ 1/4,4` |
