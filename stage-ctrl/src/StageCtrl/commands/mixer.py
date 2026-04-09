"""Команды микшера: MUTE, SOLO, VOLUME, SEND."""

from .registry import command
from ..parser.arg_parser import ArgNumber, ArgFlag, ArgStr, ArgRamp, ArgExplRange
from ..services.mixer_service import MixerService

_svc = None


def _get_svc(animator, log):
    global _svc
    if _svc is None:
        _svc = MixerService(animator, log)
    return _svc


@command("MUTE")
def handle_mute(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """MUTE TARGET ON|OFF

    Примеры:
      MUTE "KICK" ON
      MUTE ALL OFF
      MUTE "PAD*" ON
    """
    svc = _get_svc(animator, log)
    tracks = _resolve_tracks(stmt, channel_map, log, "MUTE")
    value = _get_flag(stmt, default=True)
    for track in tracks:
        svc.set_mute(track, value)


@command("SOLO")
def handle_solo(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """SOLO TARGET ON|OFF

    Примеры:
      SOLO "KICK" ON
      SOLO ALL OFF
    """
    svc = _get_svc(animator, log)
    tracks = _resolve_tracks(stmt, channel_map, log, "SOLO")
    value = _get_flag(stmt, default=True)
    for track in tracks:
        svc.set_solo(track, value)


@command("VOLUME", "VOL")
def handle_volume(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """VOLUME TARGET value | VOLUME TARGET start..end easing duration

    value: 0..100 (100 = 0 dB, соответствует нормализованному 1.0)

    Примеры:
      VOLUME "KICK" 85
      VOLUME "PAD" 0..80 inSine 8bar
      VOL ALL 70
    """
    svc = _get_svc(animator, log)
    tracks = _resolve_tracks(stmt, channel_map, log, "VOLUME")
    if not stmt.args:
        log.error("VOLUME: value argument required")
        return

    arg = stmt.args[0]
    for track in tracks:
        if isinstance(arg, ArgNumber):
            svc.set_volume(track, arg.value)
        elif isinstance(arg, ArgRamp):
            spec = arg.spec
            svc.ramp_volume(track, spec.start, spec.end, spec.easing, spec.duration_bars)
        else:
            log.error(f"VOLUME: unexpected arg type {type(arg)}")


@command("SEND")
def handle_send(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """SEND TARGET LETTER value | SEND TARGET LETTER start..end easing duration

    LETTER: A, B, C... (Return треки)

    Примеры:
      SEND "BASS" A 40
      SEND ALL A 0..60 inCubic 4bar
      SEND "KICK" B 0
    """
    svc = _get_svc(animator, log)
    tracks = _resolve_tracks(stmt, channel_map, log, "SEND")

    if len(stmt.args) < 2:
        log.error("SEND: requires LETTER and VALUE")
        return

    letter_arg = stmt.args[0]
    val_arg = stmt.args[1]

    if not isinstance(letter_arg, ArgStr):
        log.error(f"SEND: first arg must be return letter (A/B/C), got {type(letter_arg)}")
        return

    letter = letter_arg.value.upper()

    for track in tracks:
        if isinstance(val_arg, ArgNumber):
            svc.set_send(song, track, letter, val_arg.value)
        elif isinstance(val_arg, ArgRamp):
            spec = val_arg.spec
            svc.ramp_send(song, track, letter, spec.start, spec.end,
                          spec.easing, spec.duration_bars)
        else:
            log.error(f"SEND: unexpected value arg type {type(val_arg)}")


def _resolve_tracks(stmt, channel_map, log, verb):
    if stmt.channel is None:
        log.error(f"{verb}: channel target required")
        return []
    return channel_map.resolve(stmt.channel)


def _get_flag(stmt, default: bool) -> bool:
    for arg in stmt.args:
        if isinstance(arg, ArgFlag):
            return arg.value
    return default
