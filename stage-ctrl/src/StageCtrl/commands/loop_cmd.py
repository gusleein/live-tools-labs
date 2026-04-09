"""Команды управления петлями и квантизацией: LOOP."""

from .registry import command
from ..parser.arg_parser import ArgNumber, ArgDuration, ArgArray

_QUANTIZE_MAP = {
    # fraction bars → Live quantization value
    # Live.Song.Quantization enum:
    # q_no_q=0, q_8_bars=1, q_4_bars=2, q_2_bars=3, q_bar=4,
    # q_half=5, q_quarter=6, q_eight=7, q_sixtenth=8, q_thirtytwoth=9
    0.0:   0,   # no quantize
    8.0:   1,
    4.0:   2,
    2.0:   3,
    1.0:   4,   # 1 bar
    0.5:   5,   # 1/2
    0.25:  6,   # 1/4
    0.125: 7,   # 1/8
    0.0625: 8,  # 1/16
}


@command("LOOP")
def handle_loop(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """LOOP [TARGET] length [,repeats]

    Устанавливает длину клипа (clip_loop_length) и опционально кол-во повторов.
    Без TARGET — изменяет clip_trigger_quantization глобально.

    Примеры:
      LOOP 1/4,3       → loop length 1/4 bar, 3 repeats (sequence)
      LOOP "BASS":@ 1/2  → текущий клип BASS, loop length 1/2 bar
      LOOP 2bar        → глобальная квантизация 2 bars
    """
    if stmt.channel is None:
        _set_global_quantization(stmt, song, log)
        return

    tracks = channel_map.resolve(stmt.channel)
    for track in tracks:
        clip_map = clip_maps.get(id(track))
        if clip_map is None:
            continue
        slots = clip_map.resolve(stmt.clip)
        for slot in slots:
            if slot.has_clip:
                _set_clip_loop(stmt, slot.clip, log)


def _set_global_quantization(stmt, song, log):
    if not stmt.args:
        log.error("LOOP: duration argument required")
        return
    arg = stmt.args[0]
    if isinstance(arg, ArgDuration):
        bars = abs(arg.bars)
        q_val = _nearest_quantization(bars)
        song.clip_trigger_quantization = q_val
        log.info(f"LOOP: global quantization → {bars}bar (q={q_val})")
    else:
        log.error(f"LOOP: expected duration, got {type(arg)}")


def _set_clip_loop(stmt, clip, log):
    if not stmt.args:
        log.error("LOOP: duration argument required")
        return
    arg = stmt.args[0]
    if isinstance(arg, ArgDuration):
        bars = abs(arg.bars)
        clip.loop_end = clip.loop_start + bars * 4   # 1 bar = 4 beats в Ableton
        log.debug(f"LOOP: clip '{clip.name}' loop_length={bars}bar")
    elif isinstance(arg, ArgArray):
        # Массив длин — последовательное переключение (продвинутый кейс)
        log.debug(f"LOOP: array mode not yet implemented")
    else:
        log.error(f"LOOP: expected duration, got {type(arg)}")


def _nearest_quantization(bars: float) -> int:
    """Находит ближайшее значение квантизации."""
    best_key = min(_QUANTIZE_MAP.keys(), key=lambda k: abs(k - bars))
    return _QUANTIZE_MAP[best_key]
