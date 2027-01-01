import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from telegram.ext import CommandHandler

from app import bot
from app.handlers.help import help_command


EXPECTED_COMMANDS = {
    "start", "help", "privacy", "terms", "disclaimer", "about", "version",
    "news", "hackernews", "bleepingcomputer", "securityweek", "sans", "krebs",
    "darkreading", "talos", "cisa", "tools", "cves", "briefing", "brefing", "threat",
    "alerts", "subscribe", "unsubscribe",
}


class BotRegistrationTests(unittest.TestCase):
    def test_all_public_commands_are_registered_exactly_once(self):
        with patch.object(bot, "BOT_TOKEN", "123456:TEST_TOKEN"):
            application = bot.create_application()

        registered = []
        for handlers in application.handlers.values():
            for handler in handlers:
                if isinstance(handler, CommandHandler):
                    registered.extend(handler.commands)

        self.assertEqual(set(registered), EXPECTED_COMMANDS)
        self.assertEqual(len(registered), len(EXPECTED_COMMANDS))

    def test_help_documents_every_registered_command(self):
        message = type("Message", (), {"reply_text": AsyncMock()})()
        update = type("Update", (), {"effective_message": message})()

        asyncio.run(help_command(update, None))
        help_text = message.reply_text.await_args.args[0]
        for command in EXPECTED_COMMANDS:
            with self.subTest(command=command):
                self.assertIn(f"/{command}", help_text)


if __name__ == "__main__":
    unittest.main()
