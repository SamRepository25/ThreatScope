import logging

from telegram.ext import (
    Application,
    CommandHandler,
)
from telegram.request import HTTPXRequest

from app.config import BOT_TOKEN

from app.handlers.start import start
from app.handlers.help import help_command
from app.handlers.legal import legal_command
from app.handlers.about import about
from app.handlers.version import version
from app.handlers.error import error_handler
from app.handlers.news import news_command
from app.handlers.hackernews import hackernews_command
from app.handlers.bleepingcomputer import bleepingcomputer_command
from app.handlers.securityweek import securityweek_command
from app.handlers.sans import sans_command
from app.handlers.krebs import krebs_command
from app.handlers.darkreading import darkreading_command
from app.handlers.talos import talos_command
from app.handlers.tools import tools_command
from app.handlers.cves import cves_command
from app.handlers.cisa import cisa_command
from app.handlers.briefing import briefing_command
from telegram.ext import (
    MessageHandler,
    filters,
)

from app.handlers.fallback import unknown_command
logger = logging.getLogger(__name__)


async def log_command_update(update, context):
    message = update.effective_message
    if message and message.text:
        command = message.text.split(maxsplit=1)[0]
        logger.info(
            "Received Telegram command %s (update_id=%s).",
            command,
            update.update_id,
        )


from app.intelligence import (
    alerts_command, subscribe, threat_command, unsubscribe,
    intelligence_post_init, intelligence_post_shutdown,
)


def create_application():
    token = BOT_TOKEN.strip() if BOT_TOKEN else ""
    if not token or ":" not in token:
        raise RuntimeError(
            "BOT_TOKEN is missing or has an invalid format. Configure it in the host environment."
        )

    request = HTTPXRequest(
        connect_timeout=10.0,
        read_timeout=30.0,
        write_timeout=10.0,
        pool_timeout=10.0,
    )
    get_updates_request = HTTPXRequest(
        connect_timeout=10.0,
        read_timeout=35.0,
        write_timeout=10.0,
        pool_timeout=10.0,
    )

    application = (
        Application.builder()
        .token(token)
        .request(request)
        .get_updates_request(get_updates_request)
        .post_init(intelligence_post_init)
        .post_shutdown(intelligence_post_shutdown)
        .build()
    )

    # Log command receipt without logging message bodies or user identifiers.
    application.add_handler(
        MessageHandler(filters.COMMAND, log_command_update, block=False),
        group=-1,
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("privacy", legal_command))
    application.add_handler(CommandHandler("terms", legal_command))
    application.add_handler(CommandHandler("disclaimer", legal_command))
    application.add_handler(CommandHandler("about", about))
    application.add_handler(CommandHandler("version", version))
    application.add_handler(CommandHandler("news", news_command))
    application.add_handler(CommandHandler("hackernews", hackernews_command))
    application.add_handler(CommandHandler("bleepingcomputer", bleepingcomputer_command))
    application.add_handler(CommandHandler("securityweek", securityweek_command))
    application.add_handler(CommandHandler("sans", sans_command))
    application.add_handler(CommandHandler("krebs", krebs_command))
    application.add_handler(CommandHandler("darkreading", darkreading_command))
    application.add_handler(CommandHandler("talos", talos_command))
    application.add_handler(CommandHandler("cisa", cisa_command))
    application.add_handler(CommandHandler("tools", tools_command))
    application.add_handler(CommandHandler("cves", cves_command))
    application.add_handler(CommandHandler("briefing", briefing_command))
    application.add_handler(CommandHandler("brefing", briefing_command))
    application.add_handler(CommandHandler("threat", threat_command))
    application.add_handler(CommandHandler("alerts", alerts_command))
    application.add_handler(CommandHandler("subscribe", subscribe))
    application.add_handler(CommandHandler("unsubscribe", unsubscribe))
    application.add_error_handler(error_handler)

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            unknown_command,
        )
    )

    return application
