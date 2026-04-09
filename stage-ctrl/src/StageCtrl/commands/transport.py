"""Команды управления воспроизведением: STOP, SCENE, LAUNCH."""

from .registry import command
from ..parser.arg_parser import ArgNumber, ArgStr
from ..services.transport_service import TransportService

_svc = None


def _get_svc(log):
    global _svc
    if _svc is None:
        _svc = TransportService(log)
    return _svc


@command("STOP")
def handle_stop(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """STOP [TARGET]

    Без TARGET — останавливает всё (stop_all_clips).
    С TARGET    — останавливает конкретный слот.

    Примеры:
      STOP
      STOP "KICK":@
      STOP "BASS":3
    """
    svc = _get_svc(log)
    if stmt.channel is None:
        svc.stop_all(song)
        return

    tracks = channel_map.resolve(stmt.channel)
    for track in tracks:
        clip_map = clip_maps.get(id(track))
        if clip_map is None:
            continue
        slots = clip_map.resolve(stmt.clip)
        for slot in slots:
            svc.stop_slot(slot)


@command("SCENE")
def handle_scene(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """SCENE N | SCENE "name"

    Запускает сцену по номеру (1-based) или по имени.

    Примеры:
      SCENE 3
      SCENE "dark intro"
    """
    svc = _get_svc(log)
    if not stmt.args:
        log.error("SCENE: argument required")
        return

    arg = stmt.args[0]
    if isinstance(arg, ArgNumber):
        idx = int(arg.value) - 1  # 1-based → 0-based
        svc.launch_scene(song, idx)
    elif isinstance(arg, ArgStr):
        i, _ = svc.find_scene_by_name(song, arg.value)
        if i is not None:
            svc.launch_scene(song, i)
    else:
        log.error(f"SCENE: unexpected arg type {type(arg)}")


@command("LAUNCH")
def handle_launch(stmt, song, channel_map, clip_maps, device_maps, animator, log):
    """LAUNCH TARGET

    Запускает клип по адресу.

    Примеры:
      LAUNCH "BASS":4
      LAUNCH "KICK"/"acid loop"
    """
    svc = _get_svc(log)
    if stmt.channel is None:
        log.error("LAUNCH: channel required")
        return

    tracks = channel_map.resolve(stmt.channel)
    for track in tracks:
        clip_map = clip_maps.get(id(track))
        if clip_map is None:
            continue
        slots = clip_map.resolve(stmt.clip)
        for slot in slots:
            svc.launch_slot(slot)
