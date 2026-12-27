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
            pending = await control.feedback_pending(cursor, 16)
            if not pending:
                cursor = ""
                await asyncio.sleep(0.01)
                continue
            observations = await asyncio.gather(*(read_one(item) for item in pending))
            for item, evidence in zip(pending, observations, strict=True):
                cursor = item.command.command_id
                if evidence is not None:
                    await control.append_feedback(cursor, evidence)
        except Exception:
            logging.getLogger(__name__).exception("Commander feedback collection failed")
            await asyncio.sleep(1)
