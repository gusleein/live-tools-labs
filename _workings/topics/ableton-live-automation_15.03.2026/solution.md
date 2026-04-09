# solution_1: Стратегия автоматизации Ableton для hard psytek live set

## Принятое решение

Использовать **оба инструмента** для разных фаз работы:

| Фаза | Инструмент | Когда |
|------|-----------|-------|
| Перформанс (реалтайм) | **ClyphX** | Во время выступления |
| Подготовка шаблонов | **AbletonOSC/pylive** | До выступления, при разработке |

**Приоритет первого шага: ClyphX** — даёт немедленный результат без M4L, напрямую решает проблему управления сетом без контроллера.

---

## ClyphX: применение в hard psytek live set

### Установка
1. Скачать релиз с https://github.com/ldrolez/clyphx-live11
2. Распаковать в `~/Music/Ableton/User Library/Remote Scripts/`
3. В Ableton: Preferences → MIDI → добавить ClyphX как Control Surface (Input/Output = None)
4. Перезапустить Ableton

### Применение 1: X-Clips как кнопки управления

Создать отдельный трек `CONTROL` (или несколько) с X-Clips. Клип = команда. Мышью кликаешь — выполняется.

**Примеры для psytek перформанса:**

```
Название клипа                          Что делает
─────────────────────────────────────── ────────────────────────────────
[DROP] STOPALL                          Стоп всех клипов (break/drop)
[BPM+] BPM >5                          BPM +5
[BPM-] BPM <5                          BPM -5
[RAMP UP] BPM RAMP 16 175              Плавный разгон до 175 за 16 бар
[RAMP DOWN] BPM RAMP 8 145             Плавное замедление до 145 за 8 бар
[MUTE FX] "FX GROUP"/MUTE ON           Заглушить группу FX
[SOLO KICK] "KICK"/SOLO ON             Соло на kick
[UNSOLO] UNSOLO                        Снять все solo
[DARK MODE] "DARK PADS"/MUTE OFF ; "DARK BASS"/MUTE OFF ; "ACID"/MUTE ON
[RESET MIX] ALL/VOL RESET ; ALL/SEND A RESET
```

### Применение 2: PSEQ — пошаговые переходы

Один клип, каждый клик = следующий шаг перехода:

```
[BUILD] (PSEQ) "PERC"/MUTE OFF ; "STAB"/MUTE OFF ; "LEAD"/MUTE OFF ; BPM RAMP 8 165
```
Первый клик → добавляет перкуссию. Второй → стаб. Третий → лид + разгон BPM.

### Применение 3: SNAP — морфинг между состояниями

```
# Capture state A (разреженная секция)
[SNAP A] 1-8/SNAP MIX

# Recall state A с переходом за 4 бита
Трек "CLYPHX SNAPE [S4]" + клип [SNAP A RECALL]
```

Идеально для перехода darkpsy атмосфера → hard techno drop.

### Применение 4: Device control

```
[DIST+] "KICK"/DEV"Saturator" P1 >10   Добавить дистошн на kick
[FILTER SW] "BASS"/DEV P3 RND          Рандомный фильтр на басс
[FX RESET] "FX SEND"/DEV RESET         Сбросить девайс на FX Return
```

### Применение 5: Startup Actions

В UserSettings.txt прописать что выполнять при открытии сета:
```
GQ 1 BAR ; BPM 150 ; ALL/MON OFF
```

---

## AbletonOSC/pylive: применение для подготовки

### Когда использовать
- Создание нового шаблона сета с правильной структурой треков
- Массовое переименование и перекраска треков
- Применение naming conventions к существующему сету
- Будущее: генерация структуры из конфиг-файла

### Требования
- Ableton Live Suite (нужен Max for Live для AbletonOSC)
- Python 3.x
- Установка: AbletonOSC как M4L девайс + `pip install pylive`

### Базовый пример (шаблон трека)

```python
import live

# Подключение к Ableton
set = live.Set()
set.scan()

# Переименование треков по naming convention
track_names = ["KICK", "BASS", "PERC", "DARK PAD", "LEAD", "FX SEND", "CONTROL"]
for i, name in enumerate(track_names):
    set.tracks[i].name = name

# Установить BPM
set.tempo = 150.0
```

### Статус инструментов (2026)
- **AbletonOSC**: активно поддерживается, рекомендован
- **pylive**: менее активен, может быть устаревшим — проверить совместимость с текущей версией Ableton

---

## Что НЕ делать

- **Не использовать AbletonOSC для реалтайм перформанса** — неудобно, нет UI, задержка мысли
- **Не пытаться заменить ClyphX Python-скриптом во время выступления** — излишняя сложность
- **Не перегружать сет X-Clips** — держать CONTROL трек компактным, только нужные команды
- **Не использовать ClyphX для массовой подготовки структуры** — для этого есть pylive/OSC

---

## Приоритет реализации

1. **Установить ClyphX** → создать базовый CONTROL трек в текущем сете
2. **Собрать набор X-Clips** для типовых действий (drop, BPM ramp, mute groups)
3. **Протестировать SNAP** для перехода между секциями
4. **Позже:** установить AbletonOSC, написать скрипт генерации шаблона
