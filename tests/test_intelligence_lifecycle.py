import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import intelligence


class IntelligenceLifecycleTests(unittest.TestCase):
    def test_post_init_starts_scheduler_without_application_create_task(self):
        class FakeBot:
            async def get_me(self):
                return SimpleNamespace(username="ThreatScopeTestBot", id=1)

        class FakeApplication:
            bot = FakeBot()

        async def run():
            with patch("app.intelligence._seed_seen", new=AsyncMock()):
                await intelligence.intelligence_post_init(FakeApplication())
                self.assertTrue(intelligence._scheduler.running)
                await intelligence.intelligence_post_shutdown(FakeApplication())

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
