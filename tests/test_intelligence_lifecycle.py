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

    def test_scheduled_briefing_fetches_provider_data_once_for_all_subscribers(self):
        fake_app = SimpleNamespace(bot=SimpleNamespace(send_message=AsyncMock()))

        async def run():
            with (
                patch("app.intelligence._subscriber_ids", return_value=[101, 202, 303]),
                patch("app.intelligence.get_all_news", return_value=[
                    {"title": "Example news", "link": "https://example.com/news"}
                ]) as news,
                patch("app.intelligence.get_cves", return_value=[
                    {"id": "CVE-2027-0001", "severity": "HIGH", "link": "https://nvd.nist.gov/vuln/detail/CVE-2027-0001"}
                ]) as cves,
            ):
                await intelligence._daily_briefing_job(fake_app)

            news.assert_called_once_with(5)
            cves.assert_called_once_with()
            self.assertEqual(fake_app.bot.send_message.await_count, 3)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
