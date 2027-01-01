import asyncio
import html

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import ContextTypes

from app.feeds.news_engine import get_all_news
from app.utils.progress import run_with_progress
from app.utils.rate_limiter import is_rate_limited
from app.utils.provider_errors import user_message_for_error


NEWS_COOLDOWN = 15


async def news_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send the latest cybersecurity news."""
    user_id = update.effective_user.id
    limited, remaining = is_rate_limited(user_id, "news", NEWS_COOLDOWN)
    if limited:
        await update.effective_message.reply_text(
            f"⏳ Please wait {remaining} seconds before using /news again."
        )
        return

    loading = await update.effective_message.reply_text(
        "🛡️ <b>ThreatScope</b>\n\n"
        "🔄 Fetching the latest cybersecurity news from trusted sources…\n"
        "⏱️ Elapsed: 0s",
        parse_mode="HTML",
    )
    articles, elapsed, error = await run_with_progress(
        loading,
        asyncio.to_thread(get_all_news, limit=10),
        "Fetching cybersecurity news from trusted sources…",
    )
    if error:
        await loading.edit_text(
            user_message_for_error(error, provider="cybersecurity news providers")
            + f"\n\n⏱️ Request time: {elapsed:.1f}s"
        )
        return
    if not articles:
        await loading.edit_text(
            "⚠️ All configured cybersecurity news providers are currently unavailable. "
            f"Please try again later.\n\n⏱️ Request time: {elapsed:.1f}s"
        )
        return

    lines = ["🛡️ <b>Latest Cybersecurity News</b>", ""]
    buttons = []
    for index, article in enumerate(articles, start=1):
        title = html.escape(str(article.get("title") or "Untitled"))
        source = html.escape(str(article.get("source") or "Unknown source"))
        published = html.escape(str(article.get("published") or "Unknown"))
        lines.append(
            f"<b>{index}. {title}</b>\n🏢 {source}\n🕒 {published}\n"
        )
        link = str(article.get("link") or "")
        if link.startswith("https://"):
            buttons.append([InlineKeyboardButton(text="📖 Read Article", url=link)])
    lines.append(f"⏱️ <i>Fetched in {elapsed:.1f}s</i>")

    await loading.edit_text(
        text="\n".join(lines),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
        disable_web_page_preview=True,
    )
