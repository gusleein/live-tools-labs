"""CommandRegistry: декоратор @command и маппинг VERB → handler.

Каждый хендлер — функция с сигнатурой:
  handler(stmt, song, channel_map, clip_maps, device_maps, animator, log) → None

Регистрация: @command("MUTE") на функции в commands/*.py.
CommandRouter при инициализации собирает все хендлеры из модулей.
"""

_registry = {}


def command(*verbs: str):
    """Декоратор для регистрации хендлера команды.

    Можно указать несколько VERB-псевдонимов:
      @command("MUTE", "M")
      def handle_mute(stmt, ...): ...
    """
    def decorator(fn):
        for verb in verbs:
            _registry[verb.upper()] = fn
        return fn
    return decorator


def get(verb: str):
    """Возвращает хендлер по verb или None."""
    return _registry.get(verb.upper())


def registered_verbs() -> list:
    return list(_registry.keys())
