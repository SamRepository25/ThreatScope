import logging

from telegram import Update
from telegram.error import Conflict
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    error = context.error

    if error is not None:
        exc_info = (type(error), error, error.__traceback__)
        logger.error("Telegram update/polling error: %s", error, exc_info=exc_info)

        if isinstance(error, Conflict):
            logger.critical(
                "Telegram polling conflict: another process is using this bot token. "
                "Stop every other local, hosted, or duplicate Render instance; "
                "only one long-polling process may use this token."
            )

    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong while processing that request. Please try again."
            )
        except Exception:
            logger.exception("Failed to send an error notification to the user.")
