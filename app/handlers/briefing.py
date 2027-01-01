import asyncio
import html
from urllib.parse import urlparse

from telegram import Update
from telegram.ext import ContextTypes

from app.feeds.cves import get_cves
from app.feeds.news_engine import get_all_news
from app.utils.provider_errors import user_message_for_error


def _safe_link(value):
    url = str(value or "").strip()
    try:
        parsed = urlparse(url)
        if parsed.scheme == "https" and parsed.netloc:
            return url
    except ValueError:
        pass
    return None


def _article_line(article):
    title = html.escape(str(article.get("title") or "Untitled")[:180])
    source = html.escape(str(article.get("source") or "Source")[:60])
    url = _safe_link(article.get("link"))
    if url:
        return f"• <a href=\"{html.escape(url, quote=True)}\">{title}</a> <i>({source})</i>"
    return f"• {title} <i>({source})</i>"


def _cve_line(cve):
    cve_id = html.escape(str(cve.get("id") or "CVE")[:40])
    severity = html.escape(str(cve.get("severity") or "Unknown")[:30])
    score = html.escape(str(cve.get("score") or "N/A")[:12])
    url = _safe_link(cve.get("link"))
    try:
        is_nvd_link = url is not None and urlparse(url).hostname == "nvd.nist.gov"
    except ValueError:
        is_nvd_link = False
    if is_nvd_link:
        return f"• <a href=\"{html.escape(url, quote=True)}\">{cve_id}</a> — {severity} ({score})"
    return f"• {cve_id} — {severity} ({score})"


async def briefing_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    loading = await message.reply_text("⏳ Preparing the latest security briefing…")

    results = await asyncio.gather(
        asyncio.to_thread(get_all_news, 5),
        asyncio.to_thread(get_cves),
        return_exceptions=True,
    )
    articles, cves = results
    failures = [result for result in results if isinstance(result, Exception)]

    if isinstance(articles, Exception):
        articles = []
    if isinstance(cves, Exception):
        cves = []

    if not articles and not cves:
        detail = user_message_for_error(
            failures[0], provider="cybersecurity intelligence providers"
        ) if failures else "⚠️ The providers returned no current records. Please try again later."
        await loading.edit_text(detail)
        return

    from datetime import datetime
    from zoneinfo import ZoneInfo

    today = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y")
    lines = [f"🛡️ <b>ThreatScope Daily Briefing — {today}</b>", ""]

    if articles:
        lines.extend(["<b>Top cybersecurity news</b>"])
        lines.extend(_article_line(article) for article in articles[:5])
    else:
        lines.extend(["<b>Top cybersecurity news</b>", "• News feed temporarily unavailable."])

    lines.extend(["", "<b>Recent CVEs</b>"])
    if cves:
        lines.extend(_cve_line(cve) for cve in cves[:3])
    else:
        lines.append("• CVE feed temporarily unavailable.")

    lines.extend(["", "<i>Informational only. Review source advisories for details.</i>"])
    output = "\n".join(lines)

    # Keep the complete HTML document within Telegram's message limit.
    if len(output) > 3900:
        output = "\n".join(lines[:2] + ["<b>Briefing shortened to fit Telegram's message limit.</b>"])
    await loading.edit_text(
        output,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )
