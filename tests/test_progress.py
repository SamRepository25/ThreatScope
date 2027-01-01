import asyncio
import unittest
from unittest.mock import AsyncMock

from app.utils.progress import run_with_progress


class ProgressHelperTests(unittest.TestCase):
    def test_returns_result_and_elapsed_time(self):
        message = type("Message", (), {"edit_text": AsyncMock()})()

        async def run():
            result, elapsed, error = await run_with_progress(
                message, asyncio.sleep(0, result="done"), "Fetching data", interval=0.01
            )
            self.assertEqual(result, "done")
            self.assertGreaterEqual(elapsed, 0)
            self.assertIsNone(error)

        asyncio.run(run())

    def test_periodically_updates_message_while_operation_is_running(self):
        message = type("Message", (), {"edit_text": AsyncMock()})()

        async def run():
            result, elapsed, error = await run_with_progress(
                message, asyncio.sleep(0.03, result="done"), "Fetching data", interval=0.005
            )
            self.assertEqual(result, "done")
            self.assertGreater(elapsed, 0)
            self.assertIsNone(error)

        asyncio.run(run())
        self.assertGreaterEqual(message.edit_text.await_count, 1)
        self.assertIn("Elapsed:", message.edit_text.await_args.args[0])

    def test_returns_provider_error_without_losing_elapsed_time(self):
        message = type("Message", (), {"edit_text": AsyncMock()})()

        async def fail():
            raise RuntimeError("provider unavailable")

        async def run():
            result, elapsed, error = await run_with_progress(
                message, fail(), "Fetching data", interval=0.01
            )
            self.assertIsNone(result)
            self.assertGreaterEqual(elapsed, 0)
            self.assertIsInstance(error, RuntimeError)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
