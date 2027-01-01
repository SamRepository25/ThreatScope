import asyncio
import html
import time
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import ContextTypes

from app.feeds.cves import get_cves
from app.feeds.news_engine import get_all_news
from app.utils.progress import run_with_progress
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


async def _timed_provider_call(function, *args, **kwargs):
    started = time.monotonic()
    try:
        result = await asyncio.to_thread(function, *args, **kwargs)
        return result, time.monotonic() - started, None
    except Exception as exc:
        return None, time.monotonic() - started, exc


async def _fetch_briefing():
    return await asyncio.gather(
        _timed_provider_call(get_all_news, 5),
        _timed_provider_call(get_cves),
    )


async def briefing_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    loading = await update.effective_message.reply_text(
        "⏳ Preparing your ThreatScope briefing…\n"
        "🔄 Fetching cybersecurity news and CVEs concurrently…\n"
        "⏱️ Elapsed: 0s"
    )
    results, total_elapsed, outer_error = await run_with_progress(
        loading,
        _fetch_briefing(),
        "Fetching cybersecurity news and CVEs concurrently…",
    )
    if outer_error:
        await loading.edit_text(
            user_message_for_error(outer_error, provider="cybersecurity intelligence providers")
            + f"\n\n⏱️ Total time: {total_elapsed:.1f}s"
        )
        return

    (articles, news_elapsed, news_error), (cves, cve_elapsed, cve_error) = results
    failures = [error for error in (news_error, cve_error) if error]
    articles = articles or []
    cves = cves or []

    if not articles and not cves:
        detail = (
            user_message_for_error(failures[0], provider="cybersecurity intelligence providers")
            if failures else "⚠️ The providers returned no current records. Please try again later."
        )
        await loading.edit_text(detail + f"\n\n⏱️ Total time: {total_elapsed:.1f}s")
        return

    today = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y")
    lines = [f"🛡️ <b>ThreatScope Daily Briefing — {today}</b>", ""]
    lines.extend(["<b>Top cybersecurity news</b>"])
    if articles:
        lines.extend(_article_line(article) for article in articles[:5])
    else:
        lines.append("• News feed temporarily unavailable.")

    lines.extend(["", "<b>Recent CVEs</b>"])
    if cves:
        lines.extend(_cve_line(cve) for cve in cves[:3])
    else:
        lines.append("• CVE feed temporarily unavailable.")

    lines.extend([
        "",
        f"⏱️ News: {news_elapsed:.1f}s · CVEs: {cve_elapsed:.1f}s",
        f"⏱️ <b>Total time: {total_elapsed:.1f}s</b>",
        "<i>Informational only. Review source advisories for details.</i>",
    ])
    output = "\n".join(lines)
    if len(output) > 3900:
        output = "\n".join(lines[:2] + ["<b>Briefing shortened to fit Telegram's message limit.</b>"] + lines[-3:])
    await loading.edit_text(output, parse_mode="HTML", disable_web_page_preview=True)
