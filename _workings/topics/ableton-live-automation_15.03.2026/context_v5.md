# context_v5: Micro-DSL — финальная грамматика

## Терминология

- **Канал** = трек = вертикальная полоса в Session View (канал баса, канал бочки)
- **Клип** = содержимое ячейки на пересечении канала и строки

---

## Структура команды

```
[LABEL] STMT [; STMT ...]

LABEL   := "[" любой текст "]"   — обязательно, детектор command clip + читаемость
STMT    := VERB [TARGET] [ARGS...]
VERB    := одно слово в верхнем регистре
```

Парсер: срезает LABEL до `]`, делит по ` ; `, токенизирует каждый STMT.

---

## Адресация — TARGET

### Канал

```
"name"          → по имени (ошибка если несколько совпадений)
"name"#N        → N-й канал с таким именем (1-indexed)
"name"#all      → все каналы с именем точно "name"
"glob*"         → все каналы, имя которых соответствует glob
#N              → по абсолютному индексу
ALL             → все каналы
```

### Клип внутри канала (через `/` или `:`)

```
"KICK":N           → клип по индексу строки (сцены)
"KICK":@           → текущий играющий клип на канале
"KICK"/"name"      → первый клип с точным именем
"KICK"/"glob*"     → все клипы matching glob
"KICK"/"glob*":N   → N-й из найденных по glob
"glob*":N          → N-й канал из найденных по glob
```

`:@` — единственный алиас для "текущий играющий" (`:playing` не используется).

---

## Типы аргументов

```
number    → 145 | 0.85 | -3
string    → "KICK" | "Auto Filter"           (кавычки, поддержка пробелов)
flag      → ON | OFF
fraction  → 1/4 | 1/32 | 3/2 | 2bar         (музыкальное время; 2/1 = 2bar)
keyword   → RND | ALL | RAMP                 (зарезервированные слова)
array     → [3, 2, 6, 1] | [200, 400, 800]  (квадратные скобки, запятая)
range     → два режима (см. ниже)
```

### Range — два режима

**Explicit steps** — мгновенно / без временного контекста:
```
1..100            → шаг +1 (по умолчанию по направлению)
100..0            → шаг -1
1..100(n+5)       → шаг +5
100..0(n-10)      → шаг -10
1..2(n+0.1)       → шаг +0.1
```

**Smooth ramp** — с временем и easing-функцией:
```
1..100 outCubic 4bar
100..0 inExpo 2bar
0..80 inOutSine 8bar
```

Синтаксис: `start..end easing duration`

### Easing-функции (CSS-style)
```
linear
inSine | outSine | inOutSine
inQuad | outQuad | inOutQuad
inCubic | outCubic | inOutCubic
inQuart | outQuart | inOutQuart
inQuint | outQuint | inOutQuint
inExpo | outExpo | inOutExpo
inCirc | outCirc | inOutCirc
inBack | outBack | inOutBack
inElastic | outElastic | inOutElastic
inBounce | outBounce | inOutBounce
```

---

## Команды

### TRANSPORT
```
STOP                         → стоп всех клипов
STOP "KICK":@                → стоп конкретного клипа
SCENE N                      → запустить сцену по индексу
SCENE "name"                 → запустить сцену по имени
LAUNCH "BASS":4              → запустить клип в слоте
LAUNCH "BASS"/"acid*":1      → запустить первый клип matching glob
```

### TEMPO
```
BPM 145
BPM 145..175 outCubic 16bar
BPM 145..175(n+5) 4bar
```

### MIXER
```
MUTE "KICK" ON|OFF
MUTE "KICK*" ON|OFF
MUTE ALL ON|OFF
SOLO "KICK" ON|OFF
SOLO ALL OFF
VOLUME "KICK" 85
VOLUME "KICK" 100..0 outQuad 4bar
VOLUME ALL 100..0 outCubic 16bar
SEND "BASS" A 40
SEND "PAD" A 0..60 inCubic 4bar
SEND ALL A 80..0 outQuad 4bar
```

### DEVICE
```
DEV "KICK" "Saturator" ON|OFF
DEV "KICK" "Saturator" "Drive" 80
DEV "KICK" "Saturator" "Drive" 0..80 outCubic 4bar
DEV "BASS" "Auto Filter" "Frequency" [200, 400, 800, 1600] 2bar
DEV "FX" "Redux" "Bit Depth" RND
```

### LOOP
```
LOOP 1/4,3              → повторить цепочку команд 3 раза каждые 1/4
LOOP 1/4                → бесконечно до STOP
LOOP "BASS":@ 1/2       → loop size клипа = 1/2
LOOP "KICK":@ 1/16,4    → loop клипа 4 раза по 1/16
```

LOOP в начале или конце цепочки — применяется ко всем STMT в клипе.

---

## Config

```python
# config.py
LOG_ENABLED  = True           # писать в Ableton Log.txt
LOG_LEVEL    = "ERROR"        # "DEBUG" | "INFO" | "ERROR"
SILENT_FAIL  = True           # True = неизвестная команда → лог, продолжение
                              # False = неизвестная команда → exception
```

---

## Примеры — 40 реальных command clips

```
[STOP] STOP
[DROP] STOP ; BPM 145
[SCENE 3] SCENE 3
[SCENE DARK] SCENE "dark section"

[BPM 145] BPM 145
[BPM 175] BPM 175
[RAMP UP] BPM 145..175 outCubic 16bar
[RAMP DOWN] BPM 175..145 inQuad 8bar
[RAMP FAST] BPM 145..175(n+5) 4bar
[RAMP SLOW] BPM 145..175 inOutSine 32bar

[MUTE KICK] MUTE "KICK" ON
[KICK IN] MUTE "KICK" OFF
[MUTE ALL] MUTE ALL ON
[UNMUTE] MUTE ALL OFF
[MUTE DRUMS] MUTE "KICK*" ON ; MUTE "HH*" ON ; MUTE "PERC*" ON
[SOLO KICK] SOLO "KICK" ON
[UNSOLO] SOLO ALL OFF

[FADE KICK] VOLUME "KICK" 100..0 outQuad 4bar
[FADE IN PAD] VOLUME "PAD" 0..85 inSine 8bar
[FADE OUT ALL] VOLUME ALL 100..0 outCubic 16bar
[KICK VOL] VOLUME "KICK" 85

[REVERB UP] SEND "PAD" A 0..60 inCubic 4bar
[REVERB DOWN] SEND "PAD" A 60..0 outCubic 2bar
[DELAY BASS] SEND "BASS" B 40
[FX FADE] SEND ALL A 80..0 outQuad 4bar

[LAUNCH BASS] LAUNCH "BASS":4
[ACID LINE] LAUNCH "BASS"/"acid*":1
[DARK PAD] LAUNCH "PAD"/"dark*":1
[LOOP BASS] LOOP "BASS":@ 1/2
[MICRO] LOOP "KICK":@ 1/16,4

[SAT ON] DEV "KICK" "Saturator" ON
[SAT OFF] DEV "KICK" "Saturator" OFF
[DRIVE UP] DEV "KICK" "Saturator" "Drive" 0..80 outCubic 4bar
[FILTER SWEEP] DEV "BASS" "Auto Filter" "Frequency" 200..8000 outSine 8bar
[FILTER STEPS] DEV "BASS" "Auto Filter" "Frequency" [200, 400, 800, 1600, 3200] 2bar
[RND REDUX] DEV "FX" "Redux" "Bit Depth" RND

[BUILD] BPM 145..175 outCubic 16bar ; MUTE "KICK" OFF ; VOLUME "PAD" 0..70 inSine 8bar
[BREAKDOWN] MUTE "KICK*" ON ; SEND ALL A 0..80 inSine 4bar ; BPM 175..145 inQuad 8bar
[GLITCH] LOOP 1/16,8 ; MUTE "KICK":@ ON ; MUTE "KICK":@ OFF
[OUTRO] BPM 175..145 inQuad 16bar ; VOLUME ALL 100..0 outCubic 32bar
```
