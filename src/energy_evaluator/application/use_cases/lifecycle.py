"""先完成封窗事务，再发布新代。失败时不替换测量绑定。"""

from collections.abc import Awaitable, Callable

type SourceKey = tuple[str, str]


async def activate_generation[T](
    old: dict[SourceKey, T],
    new: dict[SourceKey, T],
    describe: Callable[[T], tuple[object, dict[SourceKey, object]]],
    reload_tasks: Callable[[set[str]], Awaitable[None]],
    publish: Callable[[dict[SourceKey, T]], None],
) -> None:
    affected: set[str] = set()
    for key, previous in old.items():
        devices, plans = describe(previous)
        next_devices, next_plans = describe(new[key]) if key in new else (None, {})
        affected.update(
            identity[0]
            for identity, plan in plans.items()
            if devices != next_devices or identity not in next_plans or plan != next_plans[identity]
        )
    await reload_tasks(affected)
    publish(new)
