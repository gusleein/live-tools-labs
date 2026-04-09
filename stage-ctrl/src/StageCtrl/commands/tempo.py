"""Команды управления темпом: BPM."""

from .registry import command
from ..parser.arg_parser import ArgNumber, ArgRamp
from ..services.tempo_service import TempoService

_svc = None


def _get_svc(animator, log):
    global _svc
    if _svc is None:
        _svc = TempoService(animator, log)
    return _svc


@command("BPM")
def handle_bpm(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """BPM value | BPM start..end easing duration

    Устанавливает или плавно меняет BPM.

    Примеры:
      BPM 165
      BPM 145..175 outCubic 16bar
      BPM 175..145 inSine 8bar
    """
    svc = _get_svc(animator, log)
    if not stmt.args:
        log.error("BPM: argument required")
        return

    arg = stmt.args[0]
    if isinstance(arg, ArgNumber):
        svc.set_bpm(song, arg.value)
    elif isinstance(arg, ArgRamp):
        spec = arg.spec
        svc.ramp_bpm(song, spec.start, spec.end, spec.easing, spec.duration_bars)
    else:
        log.error(f"BPM: unexpected arg type {type(arg)}")
