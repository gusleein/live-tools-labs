# context_v6: Вспомогательные объекты и финальная адресация

## ChannelMap — парсинг всего проекта при старте

Строится один раз при `__init__`, инвалидируется через `song.tracks_listener`.

```python
ChannelMap = {
    "KICK": {
        "ordered": [track1, track2, track3],      # все KICK, порядок = позиция в сете
        "by_global_idx": {0: track1, 3: track2, 7: track3}
    },
    "BASS": {
        "ordered": [track4],
        "by_global_idx": {1: track4}
    },
    "ALL": [track0, track1, track2, ...]          # все каналы в порядке
}
```

Glob-результаты кэшируются при первом запросе.

---

## Адресация каналов — финальная схема

```
"KICK"        → первый из ordered["KICK"]         (дефолт, без ошибки)
"KICK">N      → N-й из ordered["KICK"]            (1-indexed)
"KICK"#all    → ordered["KICK"]                   (полный список, гарантированный порядок)
"KICK*"       → glob по ключам ChannelMap
#N            → by_global_idx (глобальный индекс в сете)
ALL           → ChannelMap["ALL"]
```

**`"KICK#all"` как альтернативный синтаксис — НЕ используется.** Только `"KICK"#all`.

### Комбинированная адресация (канал + клип)

```
"KICK":5        → первый KICK, клип в строке 5
"KICK">2:5      → второй KICK, клип в строке 5
"KICK">1:5      → первый KICK, клип в строке 5 (явно)
```

Разделители: `>` = порядок в группе одноимённых каналов, `:` = сцена.

---

## ClipMap — per-channel, аналог ChannelMap для клипов

```python
ClipMap(track) = {
    "acid loop": {
        "ordered": [slot2, slot7],      # все клипы с этим именем на канале
    },
    ...
}
```

### Адресация клипов

```
/"name"         → ВСЕ клипы с точным именем (ordered["name"])
/"name":3       → третий с точным именем (1-indexed)
/"glob*"        → все matching
/"glob*":N      → N-й из matching
:N              → клип по индексу сцены
:@              → текущий играющий
```

---

## DeviceMap — per-channel, уровни 1 и 2

```python
DeviceMap(track) = {
    "Saturator": [device1, device2],    # два Saturator на канале
    "EQ Eight":  [device3],
    "FX Rack":   [rack1],
    # Уровень 2 (внутри racks):
    "Auto Filter": [nested_device1],
}
```

Адресация девайса: `"EQ Eight":4` = четвёртый EQ Eight (`:N` в контексте DEV команды).

---

## TimeParser — валидные форматы

```
1/4      → 0.25 bar
3/2      → 1.5 bar
4/1      → 4.0 bar
2bar     → 2.0 bar

2500ms   → bars = (2.5 * bpm) / 60.0
2.5s     → то же

"4"      → НЕВАЛИДНО (голое число без единицы)
```

Требует `song.tempo` для конвертации ms/s → bars.

---

## RangeParser

```
"1..100(n+5)"              → [1, 6, 11, ..., 100]      explicit steps
"100..0"                   → [100, 99, ..., 0]          шаг -1 по умолчанию
"100..0(n-10)"             → [100, 90, ..., 0]

"1..100 outCubic 4bar"     → RampSpec(start=1, end=100, easing="outCubic", duration=4.0 bars)
"1..100 outCubic 2500ms"   → RampSpec + конвертация ms→bars
"1..100 outCubic 2.5s"     → то же
```

---

## Полная карта утилит

| Утилита | Ответственность |
|---------|----------------|
| `ChannelMap` | весь проект: имя → ordered list + by_global_idx |
| `ClipMap` | per-channel: имя → ordered list клипов |
| `DeviceMap` | per-channel: имя → list девайсов (ур. 1+2) |
| `ChannelResolver` | разбор TARGET → `list[Track]` (использует ChannelMap) |
| `ClipResolver` | разбор clip-части TARGET → `list[ClipSlot]` (использует ClipMap) |
| `ReturnResolver` | A/B/C → `return_tracks[i]` |
| `TimeParser` | дробь/bar/ms/s → float bars |
| `RangeParser` | explicit → `list[float]` \| timed → `RampSpec` |
| `ArgParser` | токен → типизированное значение |
| `GlobMatcher` | `"KICK*"` → bool |
| `EasingLibrary` | `ease(t, fn)` → float, 24 CSS функции |
| `Animator` | ramp/step/cancel через task scheduler |
| `ValueNormalizer` | user 0..100 ↔ API range, enum by name/idx |
| `ListenerRegistry` | safe add/remove listeners, cleanup on disconnect |
| `Logger` | config-driven → Ableton Log.txt |
