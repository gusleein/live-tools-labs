# Архитектура Ableton Live Python API

**Версия:** Live 12.x (ableton.v3)  
**Контекст:** разработка Custom Remote Script без внешних зависимостей

---

## Entry Point — Control Surface

Ableton загружает Remote Script как **Control Surface** при старте (Preferences → MIDI → Control Surfaces).  
Это сервис, который регистрируется один раз и живёт всё время пока открыт Ableton.

```python
# Live 12 (ableton.v3)
from ableton.v3.control_surface import ControlSurface

class LiveControl(ControlSurface):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        # setup: регистрируем listeners, инициализируем состояние

    def disconnect(self):
        # cleanup: снять все listeners перед выгрузкой
        super().disconnect()

def create_instance(c_instance):
    return LiveControl(c_instance=c_instance)
```

`create_instance` — точка входа. Ableton вызывает её один раз при загрузке скрипта.  
`disconnect` — деструктор. Вызывается при выгрузке (закрытие сета, смена Control Surface).

---

## Live Object Model (LOM) — дерево состояния

Аналог Redux store: иерархическое дерево объектов, read/write, с реактивностью через listeners.

```
Song  (корень — весь .als файл)
├── tempo                    float, BPM
├── is_playing               bool
├── clip_trigger_quantization  enum
├── tracks[]                 все треки (audio + midi), индексированный массив
│   ├── name                 str
│   ├── mute / solo          bool
│   ├── volume               DeviceParameter (0.0–1.0, default 0.85)
│   ├── panning              DeviceParameter (-1.0..1.0)
│   ├── sends[]              DeviceParameter[] — уровни на Return треки
│   ├── devices[]            инструменты и эффекты
│   │   ├── name
│   │   ├── is_active        bool
│   │   └── parameters[]     DeviceParameter[]
│   │       ├── name
│   │       ├── value        float (текущее значение)
│   │       ├── min / max    float (диапазон)
│   │       └── is_enabled   bool
│   └── clip_slots[]         Session View: слоты в колонке трека
│       ├── has_clip         bool
│       ├── is_playing       bool
│       ├── is_triggered     bool (ждёт quantization)
│       └── clip             Clip | None
│           ├── name         str ← сюда пишем команды
│           ├── is_playing   bool
│           ├── playing_position  float (позиция в барах)
│           ├── length       float (длина в барах)
│           └── loop_count   int
├── return_tracks[]          Return треки (A, B, C...)
├── master_track             мастер
└── scenes[]                 строки Session View
    ├── name                 str
    └── tempo                float | None (override BPM для сцены)
```

---

## Event System — Property Listeners

Каждое свойство LOM поддерживает подписку на изменение.  
Аналог `addEventListener` / `Observable.subscribe()`.

```python
# Подписка
song.add_tempo_listener(self._on_tempo_changed)
clip_slot.add_is_playing_listener(self._on_clip_started)
track.add_mute_listener(self._on_mute_changed)

# Отписка (обязательно в disconnect())
song.remove_tempo_listener(self._on_tempo_changed)

# Проверить наличие
song.tempo_has_listener(self._on_tempo_changed)  # → bool
```

**Ключевой паттерн — pull, не push.**  
Колбэк не получает значение — это сигнал "изменилось". Актуальное значение читаешь сам:

```python
def _on_tempo_changed(self):
    current = self._song.tempo  # pull актуального состояния
```

Аналог — `MutationObserver` в DOM или `distinctUntilChanged` в RxJS без payload.

---

## Threading Model

**Single-threaded. Все колбэки выполняются на главном треде Ableton.**

| Правило | Причина |
|---------|---------|
| `time.sleep()` — НЕЛЬЗЯ | заморозит весь Ableton |
| blocking I/O — НЕЛЬЗЯ | то же |
| `async/await` — нет | нет event loop под нашим контролем |
| тяжёлые вычисления — нежелательно | дропы в аудио |

Аналог — браузерный main thread: UI (аудио движок) блокируется если поток занят.

### Task Scheduler — отложенные задачи

Встроенный планировщик для асинхронных операций. Аналог `setTimeout` / `requestAnimationFrame`:

```python
from ableton.v2.base import task

# через N секунд:
self._tasks.add(task.delay(2.0, self._do_something))

# повторяющийся тик:
self._tasks.add(task.loop(0.1, self._tick))

# цепочка:
self._tasks.add(task.sequence(
    task.delay(1.0, self._step_one),
    task.delay(1.0, self._step_two),
))
```

`task.loop` удобен для плавного изменения параметров (BPM ramp, volume fade).

---

## Session View Lifecycle

### Запуск клипа

```
User clicks ClipSlot
  → clip_slot.is_triggered = True  (listeners fire)
  → [quantization wait: ждём следующий bar/beat]
  → clip_slot.is_playing = True
  → clip.is_playing = True  (listeners fire)
  → clip loop...
  → пользователь останавливает / запускается другой клип
  → clip.is_playing = False
```

**Quantization** — задержка между кликом и реальным стартом клипа.  
Глобальная настройка: `song.clip_trigger_quantization`.  
Значение по умолчанию: `ClipTriggerQuantization.q_bar` (1 бар).

### Запуск сцены

```python
song.scenes[i].fire()
  # → все clip_slots в строке получают .fire()
  # → scene_has_listener callbacks
```

### Остановка

```python
song.stop_all_clips()       # стоп всех клипов
track.clip_slots[i].stop()  # стоп конкретного слота
```

---

## Архитектура нашего Remote Script — Command Bus

Паттерн: **event-driven command bus**.  
Аналог: MQ consumer → роутер → хендлеры.

```
ClipSlot.is_playing listener
    ↓
Читаем clip.name: "[DROP] STOPALL ; BPM RAMP 8 145"
    ↓
Parser → токенизация по ";"
    ↓
Command Router
    ├── "STOPALL"        → song.stop_all_clips()
    ├── "BPM RAMP 8 145" → task.loop: плавно меняем song.tempo за 8 баров
    ├── "MUTE ON"        → track.mute = True
    └── "DEV P3 RND"     → device.parameters[3].value = random()
```

Название клипа = сообщение в шину. Шина = Ableton engine. Консьюмер = наш Remote Script.

---

## Версии API

| Live | Python пакет | Статус |
|------|-------------|--------|
| 10–11 | `ableton.v2` | legacy |
| 12+ | `ableton.v3` | актуальный |

`ableton.v3` имеет breaking changes в структуре классов относительно v2.  
ClyphX и большинство open-source Remote Scripts написаны под v2 — на Live 12 могут не работать.
