import asyncio
import logging
import time

logger = logging.getLogger(__name__)


async def run_with_progress(message, operation, label, interval=3.0):
    """Run an awaitable while periodically editing one Telegram message with elapsed time."""
    started = time.monotonic()
    task = asyncio.create_task(operation)

    while not task.done():
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=interval)
        except asyncio.TimeoutError:
            elapsed = time.monotonic() - started
            try:
                await message.edit_text(
                    f"🔄 {label}\n⏱️ Elapsed: {elapsed:.0f}s\nStill working — this can take a little longer when providers are slow."
                )
            except Exception:
                # A progress edit must never interrupt the underlying provider request.
                logger.debug("Could not update Telegram progress message.", exc_info=True)

    elapsed = time.monotonic() - started
    try:
        return task.result(), elapsed, None
    except Exception as exc:
        return None, elapsed, exc
