class ListenerRegistry:
    """Централизованное хранилище callback-ов, подписанных через add_X_listener.

    Ableton требует явного вызова remove_X_listener перед выгрузкой скрипта —
    иначе callback держит ссылку на мёртвый объект и Ableton может упасть.

    Подписки хранятся в двух группах:
      - _global: постоянные (tracks, tempo и т.д.) — снимаются при disconnect()
      - _slot:   привязанные к slot.is_playing — снимаются при rebuild (tracks changed)
    """

    def __init__(self, log):
        self._log = log
        self._global = []  # [(obj, event, fn), ...]
        self._slot = []    # [(obj, event, fn), ...]

    def add(self, obj, event: str, fn, slot=False):
        adder = getattr(obj, f"add_{event}_listener", None)
        if adder is None:
            self._log.error(f"ListenerRegistry: no add_{event}_listener on {obj}")
            return
        try:
            adder(fn)
            if slot:
                self._slot.append((obj, event, fn))
            else:
                self._global.append((obj, event, fn))
        except Exception as e:
            self._log.error(f"ListenerRegistry.add({event}): {e}")

    def remove_slot_listeners(self):
        self._remove_list(self._slot)
        self._slot.clear()

    def remove_all(self):
        self._remove_list(self._global)
        self._global.clear()
        self.remove_slot_listeners()

    def _remove_list(self, lst):
        for obj, event, fn in lst:
            remover = getattr(obj, f"remove_{event}_listener", None)
            if remover is None:
                continue
            try:
                if getattr(obj, f"{event}_has_listener", lambda f: False)(fn):
                    remover(fn)
            except Exception as e:
                self._log.error(f"ListenerRegistry.remove({event}): {e}")
