# context_2: Архитектура Custom Remote Script — абстракция над Live API

## Сдвиг направления

**Из context_1:** рассматривали ClyphX vs AbletonOSC как готовые инструменты.

**Новый вывод:**
- ClyphX (free) не поддерживает Live 12
- ClyphX Pro — платный, по сути является Remote Script + DSL поверх Live Python API
- Используется Live 12.3.6 Suite → есть M4L, но Remote Scripts не требуют Suite
- **Решение:** строим собственный Custom Remote Script

---

## ClyphX как архитектурный образец

ClyphX Pro — это фреймворк: DSL + парсер + event listener + библиотека команд, упакованные в Remote Script.

```
Live Python API (низкий уровень)
        ↓
Custom Remote Script (наш слой абстракции)
        ↓
DSL / команды в clip.name (пользовательский уровень)
```

Наша задача: построить аналогичный слой, но с чистой архитектурой под наши задачи.

---

## Три архитектурных подхода

### A — Service Layer (Angular/Go-style)

Разбиение по доменным зонам ответственности:

```
TempoService     → BPM, ramp, quantization
MixerService     → mute/solo/volume/sends
ClipService      → запуск, стоп, чтение имён
SceneService     → запуск сцен, навигация
DeviceService    → параметры девайсов, on/off
```

**+** Знакомо, тестируемо, чёткое разделение  
**−** Сервисы пересекаются (Track затрагивают все)

---

### B — Command Pattern (CQRS-style)

Дискретные команды как первоклассные объекты:

```
StopAllCommand
RampTempoCommand(target_bpm, bars)
MuteTrackCommand(track_name, mute: bool)
SetDeviceParamCommand(track, device, param, value)
```

Текст в `clip.name` = сериализованная команда.  
Command Bus получает → роутит → исполняет.

**+** Один вектор входа, легко логировать, легко расширять  
**−** Нет встроенного state management, только side effects

---

### C — Гибридный: Core + Commands

```
[Core Layer]           ← обёртки над LOM, stateful
  TrackProxy           ← кэш состояния трека
  ClipProxy
  SceneProxy

[Command Layer]        ← операции над Core объектами
  RampTempo(song, bars, target)
  MuteGroup(track_proxy, mute)
  LaunchScene(scene_proxy)
```

**+** Чёткое разделение данных и поведения  
**+** Команды тестируемы независимо от LOM

---

## Ключевой вопрос архитектуры

> Как к нам приходят команды?

| Источник команд | Подход |
|---|---|
| Текст в `clip.name` | Command Pattern — текст → Command объект |
| Программно из кода | Service Layer — явные вызовы методов |
| Оба варианта | Services как инфраструктура + Command Bus поверх |

---

## Предварительное решение

**Command Pattern как публичный интерфейс + Services как инфраструктура:**

```
clip.name → Parser → Command → CommandRouter
                                    ↓
                           TempoService.ramp(...)
                           MixerService.mute(...)
```

Services — не публичный API, а внутренняя инфраструктура.  
Это даёт расширяемость: новый источник команд (MIDI CC, OSC) → те же Services.

---

## Открытые вопросы

1. Как именовать компоненты этого слоя в контексте Ableton? (Services / Controllers / Modules / Handlers)
2. Нужен ли stateful Core Layer (ProxyObjects) или достаточно stateless команд прямо на LOM?
3. Нужен ли нам вообще текстовый DSL как у ClyphX, или строим программный API и вызываем явно?
