"""Poll independent command evidence without blocking control or repeating writes."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from commander.application.control import CommandControl
from commander.domain.command import CommandResult, Feedback


async def observe_feedback(
    control: CommandControl, observe: Callable[[CommandResult], Awaitable[Feedback | None]]
) -> None:
    async def read_one(item: CommandResult) -> Feedback | None:
        try:
            return await observe(item)
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Feedback observation failed command=%s error=%s",
                item.command.command_id,
                type(exc).__name__,
            )
            return None

    cursor = ""
    while True:
        try:
            pending = await control.feedback_pending(cursor, 64)
            if not pending:
                cursor = ""
                await asyncio.sleep(0.01)
                continue
            results = await asyncio.gather(*(read_one(item) for item in pending))
            updates = tuple(
                (item.command.command_id, evidence)
                for item, evidence in zip(pending, results, strict=True)
                if evidence is not None
            )
            if updates:
                await control.append_feedback_many(updates)
            cursor = pending[-1].command.command_id
        except Exception:
            logging.getLogger(__name__).exception("Commander feedback collection failed")
            await asyncio.sleep(1)
