"""Animator: управление плавными изменениями параметров во времени.

Использует ableton.v2.base.task для кооперативной многозадачности.
Это единственный безопасный способ делать "async" в Ableton Remote Scripts —
task.sequence запускает шаги по одному в основном потоке Ableton.

Жизненный цикл:
  animate(key, setter, start, end, easing_fn, duration_bars, song)
    → вычисляет шаги → создаёт task.sequence → сохраняет под key

  cancel(key)  → останавливает конкретную анимацию
  cancel_all() → останавливает все при disconnect

key обычно = (track_id, param_name) — позволяет заменить предыдущую анимацию
на тот же параметр новой, не оставляя зомби-тасков.
"""

from ableton.v2.base import task

from .time_parser import bars_to_seconds
from . import easing as easing_lib

_STEPS = 64           # количество шагов на всю анимацию
_MIN_INTERVAL = 0.02  # минимальный интервал между шагами (50 fps)


class Animator:

    def __init__(self, tasks, song_provider, log):
        self._tasks = tasks          # ControlSurface._tasks (TaskGroup)
        self._song_provider = song_provider
        self._log = log
        self._active = {}            # key → task handle

    def animate(self, key, setter, start: float, end: float,
                easing_name: str, duration_bars: float):
        """Запускает плавную анимацию параметра.

        key        — уникальный идентификатор анимации (для отмены)
        setter     — callable(value: float) — применяет значение
        start/end  — диапазон значений (в пользовательских единицах)
        easing_name — строка из EasingLibrary ("outCubic", "linear", ...)
        duration_bars — продолжительность в барах (float, > 0)
        """
        self.cancel(key)

        try:
            ease = easing_lib.get(easing_name)
        except KeyError as e:
            self._log.error(f"Animator: {e}")
            ease = easing_lib.linear

        bpm = self._song_provider().tempo
        duration_sec = bars_to_seconds(abs(duration_bars), bpm)
        steps = max(1, _STEPS)
        interval = max(_MIN_INTERVAL, duration_sec / steps)

        self._log.debug(
            f"Animator: key={key} {start}→{end} {easing_name} "
            f"{duration_bars}bar ({duration_sec:.2f}s, {steps} steps)"
        )

        step_tasks = []
        for i in range(steps + 1):
            t_norm = i / steps
            eased = ease(t_norm)
            value = start + (end - start) * eased
            # Захватываем value в замыкании через default arg
            def make_step(v):
                def step(_):
                    try:
                        setter(v)
                    except Exception as e:
                        self._log.error(f"Animator step error: {e}")
                return step
            step_tasks.append(task.delay(interval, make_step(value)))

        handle = self._tasks.add(task.sequence(*step_tasks))
        self._active[key] = handle

    def animate_list(self, key, setter, values: list, interval_bars: float):
        """Воспроизводит список значений с равным интервалом.

        Используется для ExplicitRange с заданными шагами.
        """
        self.cancel(key)
        if not values:
            return

        bpm = self._song_provider().tempo
        interval_sec = max(_MIN_INTERVAL, bars_to_seconds(abs(interval_bars), bpm))

        step_tasks = []
        for value in values:
            def make_step(v):
                def step(_):
                    try:
                        setter(v)
                    except Exception as e:
                        self._log.error(f"Animator list step error: {e}")
                return step
            step_tasks.append(task.delay(interval_sec, make_step(value)))

        handle = self._tasks.add(task.sequence(*step_tasks))
        self._active[key] = handle

    def cancel(self, key):
        handle = self._active.pop(key, None)
        if handle is not None:
            try:
                handle.kill()
            except Exception:
                pass

    def cancel_all(self):
        for key in list(self._active.keys()):
            self.cancel(key)
