import unittest
from unittest.mock import patch

from telegram.ext import CommandHandler

from app import bot


class BotRegistrationTests(unittest.TestCase):
    def test_all_public_commands_are_registered(self):
        with patch.object(bot, "BOT_TOKEN", "123456:TEST_TOKEN"):
            application = bot.create_application()

        registered = set()
        for handlers in application.handlers.values():
            for handler in handlers:
                if isinstance(handler, CommandHandler):
                    registered.update(handler.commands)

        expected = {
            "start", "help", "privacy", "terms", "disclaimer", "about",
            "version", "news", "hackernews", "bleepingcomputer",
            "securityweek", "sans", "krebs", "darkreading", "talos",
            "tools", "cves", "briefing", "threat", "alerts", "subscribe",
            "unsubscribe",
        }
        self.assertTrue(expected.issubset(registered))


if __name__ == "__main__":
    unittest.main()
