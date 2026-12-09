import asyncio
import html
import math

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import ContextTypes

from app.feeds.cves import get_cves
from app.utils.rate_limiter import is_rate_limited


CVE_COOLDOWN = 10
CVE_PAGE_SIZE = 10


async def cves_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    limited, remaining = is_rate_limited(
        user_id,
        "cves",
        CVE_COOLDOWN,
    )

    if limited:
        await update.effective_message.reply_text(
            f"⏳ Please wait {remaining} seconds before using /cves again."
        )
        return

    page = 1
    if context.args:
        try:
            page = int(context.args[0])
            if page < 1:
                raise ValueError
        except (TypeError, ValueError):
            await update.effective_message.reply_text(
                "Usage: /cves or /cves 2 to open a specific page."
            )
            return

    loading = await update.effective_message.reply_text(
        "🚨 <b>ThreatScope</b>\n\n"
        "🔄 Fetching the latest CVE records from NVD…\n\n"
        "⏳ Please wait…",
        parse_mode="HTML",
    )

    cves = await asyncio.to_thread(get_cves)

    if not cves:
        await loading.edit_text("❌ Unable to fetch CVEs right now. Please try again later.")
        return

    total_pages = max(1, math.ceil(len(cves) / CVE_PAGE_SIZE))
    if page > total_pages:
        await loading.edit_text(
            f"❌ Page {page} does not exist. Available pages: 1–{total_pages}.\n"
            "Use /cves to view the latest records."
        )
        return

    start = (page - 1) * CVE_PAGE_SIZE
    page_items = cves[start:start + CVE_PAGE_SIZE]

    lines = [
        "🚨 <b>Latest CVE Records</b>",
        f"<i>Page {page}/{total_pages} · {len(cves)} records retrieved · All severity levels</i>",
        "",
    ]
    buttons = []

    for cve in page_items:
        cve_id = html.escape(str(cve.get("id", "Unknown CVE")))
        severity = str(cve.get("severity", "UNKNOWN")).upper()
        severity_icon = {
            "CRITICAL": "🔴",
            "HIGH": "🟠",
            "MEDIUM": "🟡",
            "LOW": "🟢",
            "UNSCORED": "⚪",
            "UNKNOWN": "⚪",
        }.get(severity, "⚪")
        score = html.escape(str(cve.get("score", "N/A")))
        published = html.escape(str(cve.get("published", "Unknown")))
        description_raw = str(cve.get("description", "No description available"))
        description = html.escape(description_raw[:180])
        if len(description_raw) > 180:
            description += "…"

        lines.append(
            f"<b>{cve_id}</b>\n"
            f"{severity_icon} {html.escape(severity)} ({score})\n"
            f"📅 {published}\n"
            f"{description}\n"
        )

        link = str(cve.get("link", ""))
        if link.startswith("https://nvd.nist.gov/vuln/detail/"):
            buttons.append([
                InlineKeyboardButton(text=f"📖 {cve_id}", url=link)
            ])

    navigation = []
    if page > 1:
        navigation.append(
            InlineKeyboardButton(text="⬅️ Previous", callback_data="unused")
        )
    if page < total_pages:
        navigation.append(
            InlineKeyboardButton(
                text="Next ➡️",
                url=f"https://t.me/{(await context.bot.get_me()).username}?start=cves_{page + 1}",
            )
        )

    if navigation:
        # Page navigation is provided as a command so it works without
        # introducing callback handlers or changing existing bot routing.
        nav_text = []
        if page > 1:
            nav_text.append(f"/cves {page - 1}")
        if page < total_pages:
            nav_text.append(f"/cves {page + 1}")
        lines.extend(["", "📄 <b>Pages:</b> " + " · ".join(nav_text)])

    await loading.edit_text(
        "\n".join(lines)[:3900],
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
        disable_web_page_preview=True,
    )
