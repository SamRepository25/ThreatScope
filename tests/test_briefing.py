import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.handlers import briefing


class BriefingCommandTests(unittest.TestCase):
    def test_briefing_edits_loading_message_with_news_and_cves(self):
        loading = type("Loading", (), {"edit_text": AsyncMock()})()
        message = type("Message", (), {"reply_text": AsyncMock(return_value=loading)})()
        update = type("Update", (), {"effective_message": message})()

        async def run():
            with (
                patch("app.handlers.briefing.get_all_news", return_value=[
                    {"title": "Security update", "source": "Example", "link": "https://example.com/news"}
                ]),
                patch("app.handlers.briefing.get_cves", return_value=[
                    {"id": "CVE-2027-1234", "severity": "HIGH", "score": 8.8,
                     "link": "https://nvd.nist.gov/vuln/detail/CVE-2027-1234"}
                ]),
            ):
                await briefing.briefing_command(update, None)

        asyncio.run(run())
        message.reply_text.assert_awaited_once()
        loading.edit_text.assert_awaited_once()
        output = loading.edit_text.await_args.args[0]
        self.assertIn("Security update", output)
        self.assertIn("CVE-2027-1234", output)
        self.assertEqual(loading.edit_text.await_args.kwargs["parse_mode"], "HTML")

    def test_briefing_reports_provider_failure_without_invalid_html(self):
        loading = type("Loading", (), {"edit_text": AsyncMock()})()
        message = type("Message", (), {"reply_text": AsyncMock(return_value=loading)})()
        update = type("Update", (), {"effective_message": message})()

        async def run():
            with (
                patch("app.handlers.briefing.get_all_news", side_effect=RuntimeError("internal detail")),
                patch("app.handlers.briefing.get_cves", side_effect=RuntimeError("internal detail")),
            ):
                await briefing.briefing_command(update, None)

        asyncio.run(run())
        loading.edit_text.assert_awaited_once()
        self.assertNotIn("internal detail", loading.edit_text.await_args.args[0])


if __name__ == "__main__":
    unittest.main()
