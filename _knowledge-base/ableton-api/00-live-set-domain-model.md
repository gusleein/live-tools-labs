# Live Set Domain Model

Доменная модель Ableton Live Set — иерархия сущностей, их роли и отношения.  
Это фундамент для проектирования любых решений поверх Live API.

---

## Иерархия сущностей

```
Song (корень — .als файл)
│
├── [Global State]
│   ├── tempo          — глобальный BPM (может быть переопределён на уровне Scene)
│   ├── transport      — play / stop / record
│   └── quantization   — задержка запуска клипов (глобально)
│
├── Scenes[]           — строки Session View (горизонталь)
│   ├── name / color
│   └── tempo override — локальный BPM для этой строки
│
└── Tracks[]           — колонки Session View (вертикаль)
    │
    ├── Audio Track
    │   ├── ClipSlots[] (один на каждую Scene)
    │   │   └── Clip (аудио файл)
    │   ├── Devices[]  (эффекты: EQ, компрессор, reverb...)
    │   └── sends[]    → Return Tracks
    │
    ├── MIDI Track
    │   ├── ClipSlots[]
    │   │   └── Clip (MIDI ноты)
    │   ├── Instrument (Device[0]) ← источник звука
    │   ├── Devices[]  (эффекты после инструмента)
    │   └── sends[]    → Return Tracks
    │
    ├── Group Track    — контейнер, точка субмикса
    │   ├── Child Tracks[] (Audio / MIDI вложены сюда)
    │   ├── Devices[]  (обрабатывает суммарный сигнал группы)
    │   └── sends[]    → Return Tracks
    │
    ├── Return Track   — шина параллельной обработки (A, B, C...)
    │   └── Devices[]  (reverb, delay и т.д.)
    │       ← принимает сигнал из sends всех треков
    │
    └── Master Track   — финальный выход
        └── Devices[]  (лимитер, мастер-чейн)
            ← принимает сумму всех треков + Return треков
```

---

## Session View: матрица Tracks × Scenes

```
           Track 0    Track 1    Track 2    Return A   Master
Scene 0  [ ClipSlot ][ ClipSlot ][ ClipSlot ]
Scene 1  [ ClipSlot ][ ClipSlot ][ ClipSlot ]
Scene 2  [ ClipSlot ][ ClipSlot ][ ClipSlot ]
...
```

- **ClipSlot** = пересечение конкретного трека и конкретной сцены
- Слот может быть пустым или содержать Clip
- Return и Master треки не имеют ClipSlots — они вне сетки

### Запуск

| Действие | Результат |
|----------|-----------|
| Запуск Clip | один клип в одном слоте |
| Запуск Scene | все непустые слоты в строке одновременно |
| Stop All | все клипы останавливаются |

Запуск идёт с задержкой — ждёт quantization (глобальная или per-clip).

---

## Типы треков — роли в системе

### Audio Track
- Воспроизводит аудио клипы (wav, aiff, mp3)
- Источник звука: файл на диске
- Устройства: только эффекты (нет инструмента)

### MIDI Track
- Воспроизводит MIDI клипы (ноты, CC, автоматизация)
- Источник звука: **Instrument** — первый Device в цепочке
- Без инструмента = нет звука

### Group Track
- Не имеет собственных клипов
- Агрегирует дочерние треки в один субмикс
- Mute/Solo на Group распространяется на всех дочерних
- Devices на Group обрабатывают суммарный сигнал

### Return Track
- Не запускает клипы, не является колонкой в сетке
- Получает сигнал через **sends** от других треков (параллельная обработка)
- Типичное применение: общий reverb, delay — треки посылают часть сигнала
- Количество Return треков = количество send-слотов на каждом треке

### Master Track
- Единственный, финальный выход
- Принимает суммарный сигнал: все треки + все Return треки
- Нет sends, нет ClipSlots

---

## Signal Flow

```
MIDI Clip
    ↓
Instrument (синтез / сэмплер)
    ↓
Audio signal
    ↓
Effects chain (EQ, compressor, saturation...)
    ↓
[если трек в Group → суммируется в Group]
    ↓
sends (параллельно) ──────────────→ Return Track A (reverb)
                    ──────────────→ Return Track B (delay)
    ↓
Master Track
    ↓
Output (звуковая карта)
```

---

## Ключевые отношения и влияния

| Сущность | Влияет на | Примечание |
|----------|-----------|------------|
| `Song.tempo` | всё | глобальный BPM |
| `Scene.tempo` | только при запуске этой сцены | override, не меняет Song.tempo |
| `Song.quantization` | момент старта любого клипа | глобально |
| `Group.mute` | все дочерние треки | дочерние mute не сбрасываются, но не слышны |
| `Group.solo` | изолирует группу | остальные треки mute |
| `Return` | не участвует в Scene launch | нет ClipSlots |
| `Clip.name` | — | наш вектор передачи команд |
| `Device[0]` на MIDI треке | звук трека | это инструмент |
| `sends[i]` | уровень посыла на Return i | per-track |

---

## Devices — цепочка обработки

На любом треке (кроме Master) — цепочка устройств:

```
[Instrument] → [Effect 1] → [Effect 2] → ... → выход трека
```

- На MIDI треке: `devices[0]` = инструмент (Operator, Simpler, VST...)
- На Audio треке: только эффекты
- Каждый Device имеет `parameters[]` — все ручки и переключатели
- Каждый параметр: `value`, `min`, `max`, listener на изменение

---

## Arrangement View vs Session View

| | Session View | Arrangement View |
|---|---|---|
| Структура | сетка (Tracks × Scenes) | таймлайн |
| Использование | live performance | запись, производство |
| Запуск | мышью / API, в реальном времени | воспроизведение по таймлайну |
| Наш контекст | **основной рабочий режим** | не используем |
