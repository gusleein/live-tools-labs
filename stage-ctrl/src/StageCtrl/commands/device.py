"""Команды управления устройствами: DEV."""

from .registry import command
from ..parser.arg_parser import ArgNumber, ArgFlag, ArgStr, ArgRamp
from ..services.device_service import DeviceService

_svc = None


def _get_svc(animator, log):
    global _svc
    if _svc is None:
        _svc = DeviceService(animator, log)
    return _svc


@command("DEV")
def handle_dev(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """DEV TARGET "device_name"[:N] [ON|OFF | "param" value]

    Управление устройством трека.

    Синтаксис args:
      "Saturator" ON          → вкл/выкл устройство
      "Saturator" "Drive" 80  → установить параметр
      "Saturator" "Drive" 0..80 outCubic 4bar → плавно изменить параметр

    Примеры:
      DEV "KICK" "Saturator" ON
      DEV "KICK" "Saturator" OFF
      DEV "KICK" "Saturator" "Drive" 80
      DEV "PAD" "Auto Filter" "Frequency" 200..8000 outCubic 4bar
      DEV "BASS" "FX Rack":2 ON
    """
    svc = _get_svc(animator, log)
    if stmt.channel is None:
        log.error("DEV: channel target required")
        return

    args = stmt.args
    if not args:
        log.error("DEV: device name required")
        return

    # Первый аргумент — имя устройства (строка, может содержать :N suffix)
    dev_arg = args[0]
    if not isinstance(dev_arg, ArgStr):
        log.error(f"DEV: first arg must be device name, got {type(dev_arg)}")
        return

    dev_name = dev_arg.value
    dev_nth = 1
    # Поддержка "Saturator":2 → уже распарсено как ArgStr("Saturator:2") — нужно разобрать
    if ":" in dev_name:
        parts = dev_name.rsplit(":", 1)
        try:
            dev_nth = int(parts[1])
            dev_name = parts[0]
        except ValueError:
            pass

    tracks = channel_map.resolve(stmt.channel)
    remaining = args[1:]

    for track in tracks:
        dev_map = device_maps.get(id(track))
        if dev_map is None:
            continue
        device = dev_map.find(dev_name, dev_nth)
        if device is None:
            continue

        if not remaining:
            log.error(f"DEV: no action specified for '{dev_name}'")
            continue

        first = remaining[0]

        if isinstance(first, ArgFlag):
            svc.set_on(device, first.value)

        elif isinstance(first, ArgStr):
            # "param_name" value
            param = dev_map.find_param(device, first.value)
            if param is None:
                continue
            if len(remaining) < 2:
                log.error(f"DEV: value required for param '{first.value}'")
                continue
            val_arg = remaining[1]
            if isinstance(val_arg, ArgNumber):
                svc.set_param(device, param, val_arg.value)
            elif isinstance(val_arg, ArgRamp):
                spec = val_arg.spec
                svc.ramp_param(device, param, spec.start, spec.end,
                               spec.easing, spec.duration_bars)
            else:
                log.error(f"DEV: unexpected value type {type(val_arg)}")

        elif isinstance(first, ArgNumber):
            # Bare number → установить device_on (0/1)
            svc.set_on(device, first.value > 0)

        else:
            log.error(f"DEV: unexpected action arg {type(first)}")
