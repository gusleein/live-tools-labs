# stage-ctrl

Custom Remote Script для Ableton Live 12 — DSL-управление live set через `clip.name`.

## Концепция

Command clips — пустые MIDI клипы с именем начинающимся на `[`. При запуске выполняют команды из имени:

```
[DROP] STOP ; BPM 145
[BUILD] BPM 145..175 outCubic 16bar ; MUTE "KICK" OFF
[FX] DEV "PAD" "Reverb" "Decay" 0..80 outSine 4bar
```

## Установка

```bash
make install      # деплой в User Library
make watch        # авто-деплой при изменениях (требует fswatch)
make log          # tail Ableton Log.txt
```

После `make install` — в Ableton: Preferences → Link/MIDI → Control Surfaces → добавить `StageCtrl`.

## DSL — синтаксис

```
[LABEL] VERB TARGET ARGS ; VERB TARGET ARGS ; ...
```

### Адресация каналов

```
"KICK"          первый канал с именем KICK
"KICK">2        второй KICK
"KICK"#all      все каналы KICK (список)
"KICK*"         glob — все каналы начинающиеся на KICK
ALL             все каналы
#3              канал по глобальному индексу
```

### Адресация клипов

```
"KICK":5        клип на KICK в строке 5
"KICK":@        текущий играющий клип на KICK
"KICK"/"name"   все клипы с именем name на KICK
"KICK"/"bass*"  glob по имени клипа
"KICK"/"bass*":2 второй из найденных
```

### Типы аргументов

```
145 | 0.85          число
"Auto Filter"       строка (кавычки для пробелов)
ON | OFF            флаг
1/4 | 3/2 | 2bar    музыкальное время
[200, 400, 800]     массив
1..100(n+5)         range с шагом
1..100 outCubic 4bar range с easing и временем
2500ms | 2.5s       время в ms/s
```

### Команды

| Команда | Пример |
|---------|--------|
| STOP | `STOP` / `STOP "KICK":@` |
| SCENE | `SCENE 3` / `SCENE "dark"` |
| LAUNCH | `LAUNCH "BASS":4` |
| BPM | `BPM 165` / `BPM 145..175 outCubic 16bar` |
| MUTE | `MUTE "KICK" ON` / `MUTE ALL OFF` |
| SOLO | `SOLO "KICK" ON` / `SOLO ALL OFF` |
| VOLUME | `VOLUME "KICK" 85` / `VOLUME "PAD" 0..80 inSine 8bar` |
| SEND | `SEND "BASS" A 40` / `SEND ALL A 0..60 inCubic 4bar` |
| DEV | `DEV "KICK" "Saturator" ON` / `DEV "KICK" "Saturator" "Drive" 80` |
| LOOP | `LOOP 1/4,3` / `LOOP "BASS":@ 1/2` |

## Разработка

```bash
make test     # запуск тестов
make lint     # flake8
make clean    # удалить .pyc
```

## Структура

```
src/StageCtrl/
├── core.py          главный класс StageCtrl
├── config.py        настройки
├── parser/          DSL → Statement objects
├── routing/         CommandRouter
├── commands/        хендлеры команд
├── services/        бизнес-логика работы с Live API
└── utils/           ChannelMap, Animator, EasingLibrary...
```
