# Song API Reference

Справочник по объектам Live Object Model.  
Версия: **Live 12.x (ableton.v3)**

Доступ к корню: `self.song()` внутри ControlSurface.

---

## Song — глобальные свойства

### Транспорт

| Свойство | Тип | Диапазон | Описание |
|----------|-----|----------|----------|
| `tempo` | float | 60.0–200.0 | BPM. R/W. Listener: `add_tempo_listener` |
| `is_playing` | bool | — | Транспорт запущен. R. Listener: `add_is_playing_listener` |
| `current_song_time` | float | — | Позиция в барах от начала. R. Listener: `add_current_song_time_listener` |
| `loop_start` | float | — | Начало loop region (бары) |
| `loop_length` | float | — | Длина loop region (бары) |
| `is_counting_in` | bool | — | Count-in активен |

### Quantization

| Свойство | Тип | Описание |
|----------|-----|----------|
| `clip_trigger_quantization` | enum | Задержка между кликом и стартом клипа |
| `midi_recording_quantization` | enum | Квантизация при записи MIDI |

**Значения `ClipTriggerQuantization`:**

```python
from ableton.v2.base.live_api_utils import ClipTriggerQuantization
# или через Live.Song.ClipTriggerQuantization

q_no_q    # без квантизации — мгновенный старт
q_8_bars  # 8 баров
q_4_bars  # 4 бара
q_2_bars  # 2 бара
q_bar     # 1 бар (default)
q_half    # 1/2
q_half_triplet
q_quarter # 1/4 (beat)
q_quarter_triplet
q_eighth  # 1/8
q_eighth_triplet
q_sixteenth
q_sixteenth_triplet
```

```python
# Пример: установить квантизацию на 1/4
from Live.Song import ClipTriggerQuantization
song.clip_trigger_quantization = ClipTriggerQuantization.q_quarter
```

### Уровни и микшер

| Свойство | Тип | Описание |
|----------|-----|----------|
| `master_track.volume` | DeviceParameter | Громкость мастера (0.0–1.0) |
| `master_track.output_meter_level` | float | Уровень на выходе (peak) |

---

## Song — методы

```python
song.stop_all_clips()           # стоп всех запущенных клипов
song.play_selection()           # воспроизвести с текущей позиции
song.stop_playing()             # стоп транспорта

song.create_scene(index)        # создать новую сцену
song.delete_scene(index)        # удалить сцену
song.duplicate_scene(index)     # дублировать сцену
```

---

## Track

Доступ: `song.tracks[i]`, `song.return_tracks[i]`, `song.master_track`

| Свойство | Тип | Описание |
|----------|-----|----------|
| `name` | str | Название трека. R/W |
| `mute` | bool | Заглушен. R/W. `add_mute_listener` |
| `solo` | bool | Соло. R/W. `add_solo_listener` |
| `arm` | bool | Запись вооружена (только MIDI/Audio треки) |
| `volume` | DeviceParameter | Громкость. value: 0.0–1.0 |
| `panning` | DeviceParameter | Панорама. value: -1.0..1.0 |
| `sends` | list[DeviceParameter] | Уровни на Return треки (A=0, B=1...) |
| `devices` | list[Device] | Инструменты и эффекты на треке |
| `clip_slots` | list[ClipSlot] | Слоты Session View |
| `is_foldable` | bool | Это группа треков |
| `is_grouped` | bool | Трек внутри группы |
| `color` | int | Цвет трека (RGB integer) |
| `has_midi_input` | bool | Это MIDI трек |
| `has_audio_input` | bool | Это Audio трек |

```python
# Пример: заглушить все треки кроме первого
for i, track in enumerate(song.tracks):
    track.mute = (i != 0)

# Пример: сбросить send A на всех треках
for track in song.tracks:
    if track.sends:
        track.sends[0].value = 0.0
```

---

## ClipSlot

Доступ: `song.tracks[i].clip_slots[j]`  
Индекс j соответствует строке в Session View (сцене).

| Свойство | Тип | Описание |
|----------|-----|----------|
| `has_clip` | bool | В слоте есть клип |
| `clip` | Clip \| None | Объект клипа (если `has_clip`) |
| `is_playing` | bool | Клип проигрывается. `add_is_playing_listener` |
| `is_triggered` | bool | Ждёт quantization. `add_is_triggered_listener` |
| `is_recording` | bool | Идёт запись |

```python
slot.fire()             # запустить клип / остановить если уже играет
slot.stop()             # остановить
slot.delete_clip()      # удалить клип
slot.duplicate_clip_to(target_slot)
```

---

## Clip

Доступ: `song.tracks[i].clip_slots[j].clip`

| Свойство | Тип | Описание |
|----------|-----|----------|
| `name` | str | Название клипа. R/W ← сюда пишем команды |
| `is_playing` | bool | Проигрывается. `add_is_playing_listener` |
| `playing_position` | float | Текущая позиция в барах. `add_playing_position_listener` |
| `length` | float | Длина в барах |
| `loop_start` / `loop_end` | float | Границы loop |
| `looping` | bool | Loop включён |
| `loop_count` | int | Сколько раз loop прошёл |
| `color` | int | Цвет клипа (RGB integer) |
| `muted` | bool | Клип заглушен |
| `is_audio_clip` | bool | Audio vs MIDI |

```python
clip.fire()    # запустить
clip.stop()    # остановить
clip.mute()    # toggle mute (в v2; в v3 через .muted = True)
```

---

## Device / DeviceParameter

Доступ: `song.tracks[i].devices[j]`

**Device:**

| Свойство | Тип | Описание |
|----------|-----|----------|
| `name` | str | Название девайса |
| `class_name` | str | Тип: `Saturator`, `Reverb`, `Operator`... |
| `is_active` | bool | On/off. R/W |
| `parameters` | list[DeviceParameter] | Все параметры (включая on/off как [0]) |

**DeviceParameter:**

| Свойство | Тип | Описание |
|----------|-----|----------|
| `name` | str | Название параметра |
| `value` | float | Текущее значение. R/W. `add_value_listener` |
| `min` / `max` | float | Диапазон значений |
| `is_enabled` | bool | Параметр доступен для изменения |
| `is_quantized` | bool | Дискретный (switch, enum) vs непрерывный |
| `value_items` | list[str] | Если `is_quantized` — список значений |

```python
# Найти девайс по имени и изменить параметр
def get_device(track, device_name):
    return next((d for d in track.devices if d.name == device_name), None)

saturator = get_device(kick_track, 'Saturator')
if saturator:
    saturator.parameters[1].value = 0.8  # Drive
    saturator.is_active = True
```

---

## Scene

Доступ: `song.scenes[i]`

| Свойство | Тип | Описание |
|----------|-----|----------|
| `name` | str | Название сцены. R/W |
| `tempo` | float \| None | Override BPM для сцены (None = нет override) |
| `time_signature_numerator` | int | Числитель (4 в 4/4) |
| `time_signature_denominator` | int | Знаменатель |
| `is_triggered` | bool | Сцена триггерится. `add_is_triggered_listener` |
| `color` | int | Цвет (RGB integer) |

```python
song.scenes[i].fire()           # запустить все клипы в строке
song.scenes[i].fire(force_legato=True)  # с legato
```

---

## Паттерны listener registration

```python
class MyScript(ControlSurface):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        song = self.song()

        # Глобальные listeners
        song.add_tempo_listener(self._on_tempo)

        # Listeners на каждый трек
        for track in song.tracks:
            for slot in track.clip_slots:
                slot.add_is_playing_listener(self._make_clip_handler(slot))

    def _make_clip_handler(self, slot):
        # closure чтобы захватить slot
        def handler():
            if slot.is_playing and slot.clip:
                self._parse_command(slot.clip.name)
        return handler

    def disconnect(self):
        song = self.song()
        song.remove_tempo_listener(self._on_tempo)
        # снять все listeners с треков и слотов
        super().disconnect()
```

**Важно:** если треки/клипы добавляются динамически — нужно слушать `song.add_tracks_listener` и перерегистрировать listeners.
