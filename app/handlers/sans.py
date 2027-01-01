import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from app.feeds.sans import get_sans


async def sans_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send the latest SANS ISC news."""
    articles = await asyncio.to_thread(get_sans)
    if not articles:
        await update.effective_message.reply_text("❌ Unable to fetch SANS ISC news.")
        return

    message = "🌩️ *SANS Internet Storm Center*\n\n"
    for i, article in enumerate(articles[:5], start=1):
        message += (
            f"{i}. *{article['title']}*\n"
            f"🕒 {article['published']}\n"
            f"🔗 {article['link']}\n\n"
        )
    await update.effective_message.reply_text(
        message, parse_mode="Markdown", disable_web_page_preview=True
    )
