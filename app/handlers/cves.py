import asyncio
import html
import math

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import ContextTypes

from app.feeds.cves import get_cves, _lookback_days
from app.utils.progress import run_with_progress
from app.utils.rate_limiter import is_rate_limited
from app.utils.provider_errors import user_message_for_error


CVE_COOLDOWN = 10
CVE_PAGE_SIZE = 10


def _lookback_label():
    return _lookback_days()


async def cves_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    limited, remaining = is_rate_limited(user_id, "cves", CVE_COOLDOWN)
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
        "🔄 Fetching the latest CVE records from NVD…\n"
        "⏱️ Elapsed: 0s",
        parse_mode="HTML",
    )

    cves, elapsed, error = await run_with_progress(
        loading,
        asyncio.to_thread(get_cves),
        "Fetching the latest CVE records from NVD…",
    )
    if error:
        await loading.edit_text(
            user_message_for_error(error, provider="the NVD CVE service")
            + f"\n\n⏱️ Request time: {elapsed:.1f}s"
        )
        return

    if not cves:
        await loading.edit_text(
            "⚠️ The NVD CVE service returned no records or could not complete the request. "
            f"Please try again later.\n\n⏱️ Request time: {elapsed:.1f}s"
        )
        return

    total_pages = max(1, math.ceil(len(cves) / CVE_PAGE_SIZE))
    if page > total_pages:
        await loading.edit_text(
            f"❌ Page {page} does not exist. Available pages: 1–{total_pages}.\n"
            f"Use /cves to view the latest records.\n\n⏱️ Request time: {elapsed:.1f}s"
        )
        return

    start = (page - 1) * CVE_PAGE_SIZE
    page_items = cves[start:start + CVE_PAGE_SIZE]
    lines = [
        "🚨 <b>Latest CVE Records</b>",
        f"<i>Page {page}/{total_pages} · {len(cves)} CVEs · Last {_lookback_label()} days · Newest first · All severity levels</i>",
        "",
    ]
    buttons = []

    for cve in page_items:
        cve_id = html.escape(str(cve.get("id", "Unknown CVE")))
        severity = str(cve.get("severity", "UNKNOWN")).upper()
        severity_icon = {
            "CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡",
            "LOW": "🟢", "UNSCORED": "⚪", "UNKNOWN": "⚪",
        }.get(severity, "⚪")
        score = html.escape(str(cve.get("score", "N/A")))
        published = html.escape(str(cve.get("published", "Unknown")))
        description_raw = str(cve.get("description", "No description available"))
        description = html.escape(description_raw[:180])
        if len(description_raw) > 180:
            description += "…"
        lines.append(
            f"<b>{cve_id}</b>\n{severity_icon} {html.escape(severity)} ({score})\n"
            f"📅 {published}\n{description}\n"
        )
        link = str(cve.get("link", ""))
        if link.startswith("https://nvd.nist.gov/vuln/detail/"):
            buttons.append([InlineKeyboardButton(text=f"📖 {cve_id}", url=link)])

    page_links = []
    if page > 1:
        page_links.append(f"/cves {page - 1}")
    if page < total_pages:
        page_links.append(f"/cves {page + 1}")
    if page_links:
        lines.extend(["", "📄 <b>Pages:</b> " + " · ".join(page_links)])
    lines.extend(["", f"⏱️ <i>Fetched in {elapsed:.1f}s</i>"])

    await loading.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(buttons) if buttons else None,
        disable_web_page_preview=True,
    )
