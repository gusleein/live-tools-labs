"""DeviceService: управление устройствами и их параметрами.

Операции:
  set_on(device, value: bool)        — вкл/выкл устройство (device.parameters[0])
  set_param(device, param, value)    — установить числовой параметр
  ramp_param(...)                    — плавная анимация параметра

Ableton хранит параметр устройства как Device.parameters[N].value.
Параметр 0 — всегда on/off (device_on).
"""

from ..utils.normalizer import param_range_to_normalized, normalized_to_param_range
from ..utils.device_map import DeviceMap

_DEVICE_ON_IDX = 0


class DeviceService:

    def __init__(self, animator, log):
        self._animator = animator
        self._log = log

    def set_on(self, device, value: bool):
        device.parameters[_DEVICE_ON_IDX].value = 1.0 if value else 0.0
        self._log.debug(f"DeviceService: '{device.name}' on={value}")

    def set_param(self, device, param, value: float):
        """Устанавливает параметр устройства.
        value — в нативных единицах параметра (param.min..param.max).
        """
        clamped = max(param.min, min(param.max, value))
        param.value = clamped
        self._log.debug(f"DeviceService: '{device.name}'.'{param.name}' = {clamped}")

    def ramp_param(self, device, param, start: float, end: float,
                   easing: str, duration_bars: float):
        """Плавно изменяет параметр устройства в нативных единицах."""
        start_c = max(param.min, min(param.max, start))
        end_c = max(param.min, min(param.max, end))

        def setter(v):
            param.value = v

        self._animator.animate(
            key=(id(device), param.name),
            setter=setter,
            start=start_c,
            end=end_c,
            easing_name=easing,
            duration_bars=duration_bars,
        )
        self._log.debug(
            f"DeviceService: ramp '{device.name}'.'{param.name}' "
            f"{start_c}→{end_c} {easing} {duration_bars}bar"
        )
