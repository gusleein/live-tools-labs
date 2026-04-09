"""CommandRouter: получает список Statement и вызывает нужные хендлеры.

Зависит от CommandRegistry (словарь verb → handler).
Сам не знает бизнес-логики — только маршрутизирует.
"""

# Импортируем модули команд для побочного эффекта: регистрации через @command
from ..commands import (  # noqa: F401
    transport,
    tempo,
    mixer,
    device,
    loop_cmd,
    registry,
)


class CommandRouter:

    def __init__(self, song_provider, animator, log, silent_fail: bool = True):
        self._song = song_provider
        self._animator = animator
        self._log = log
        self._silent_fail = silent_fail

    def execute(self, statements, channel_map, clip_maps, device_maps):
        """Выполняет список Statement последовательно."""
        song = self._song()
        for stmt in statements:
            self._execute_one(stmt, song, channel_map, clip_maps, device_maps)

    def _execute_one(self, stmt, song, channel_map, clip_maps, device_maps):
        handler = registry.get(stmt.verb)
        if handler is None:
            msg = f"CommandRouter: unknown verb '{stmt.verb}'"
            if self._silent_fail:
                self._log.error(msg)
                return
            raise ValueError(msg)
        try:
            handler(
                stmt=stmt,
                song=song,
                channel_map=channel_map,
                clip_maps=clip_maps,
                device_maps=device_maps,
                animator=self._animator,
                log=self._log,
            )
        except Exception as e:
            msg = f"CommandRouter: error in '{stmt.verb}': {e}"
            if self._silent_fail:
                self._log.error(msg)
            else:
                raise
