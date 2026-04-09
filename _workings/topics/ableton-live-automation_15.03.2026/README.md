# ableton-live-automation

**Дата:** 15.03.2026  
**Статус:** in_progress  
**Целевой раздел в knowledge-base:** `_knowledge-base/plugin-dev/`, `_knowledge-base/ableton-api/`

## Что прорабатываем

Разработка `stage-ctrl` — Custom Remote Script для Ableton Live 12.  
DSL-управление live set через `clip.name`, без внешних контроллеров.

## Файлы

| Файл | Содержание |
|------|------------|
| [context.md](./context.md) | Сравнение ClyphX и AbletonOSC: возможности, ограничения, применимость |
| [context_v2.md](./context_v2.md) | Архитектура Custom Remote Script: подходы к организации абстракции над Live API |
| [context_v3.md](./context_v3.md) | DSL: роль, грамматика Micro-DSL, алгоритм парсера, место в архитектуре |
| [context_v4.md](./context_v4.md) | Command clips: конвенция `[`, обнаружение на любом треке, edge detection |
| [context_v5.md](./context_v5.md) | Micro-DSL финальная грамматика: адресация, типы аргументов, easing, все команды, 40 примеров |
| [context_v6.md](./context_v6.md) | Вспомогательные объекты: ChannelMap, ClipMap, DeviceMap, утилиты, финальная адресация |
| [solution.md](./solution.md) | Решение v1: стратегия ClyphX + AbletonOSC (устарело — не поддерживает Live 12) |
| [solution_v2.md](./solution_v2.md) | Полное техническое решение stage-ctrl: архитектура, структура проекта, все фазы с кодом |
| [solution_v3.md](./solution_v3.md) | То же + подробные комментарии бизнес-логики, связей между компонентами, причин решений |

## Итог

_Заполняется после закрытия темы._
