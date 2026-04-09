from .glob_matcher import glob_to_regex


class DeviceMap:
    """Индекс устройств одного трека (max 2 уровня — трек и первый слой Rack).

    Ableton не даёт напрямую итерироваться по вложенным устройствам без
    специальных методов, поэтому строим плоский список из:
      - устройств трека (chain=None)
      - устройств первого Rack (chain=0, 1, 2...)

    Пример адресации:
      "Saturator"           → первый Saturator на треке
      "FX Rack" M1          → первый "FX Rack" Rack, chain[0] ("M1" = first chain)
      "FX Rack" M2 "Verb"   → "FX Rack" Rack, chain[1], первый Verb в нём
    """

    def __init__(self, track, log):
        self._track = track
        self._log = log
        self._devices = list(track.devices)

    def find(self, name_or_glob: str, nth: int = 1):
        """Поиск устройства по имени или glob. nth=1-based.
        Возвращает Device или None.
        """
        rx = glob_to_regex(name_or_glob)
        matches = [d for d in self._devices if rx.match(d.name)]
        if not matches:
            self._log.error(
                f"DeviceMap: '{name_or_glob}' not found on '{self._track.name}'"
            )
            return None
        i = nth - 1
        if i >= len(matches):
            self._log.error(
                f"DeviceMap: '{name_or_glob}' #{nth} not found "
                f"(only {len(matches)} found)"
            )
            return None
        return matches[i]

    def find_param(self, device, param_name: str):
        """Ищет параметр устройства по имени. Возвращает Parameter или None."""
        for p in device.parameters:
            if p.name.lower() == param_name.lower():
                return p
        self._log.error(
            f"DeviceMap: param '{param_name}' not found in device '{device.name}'"
        )
        return None
