from telegram import Update
from telegram.ext import ContextTypes


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = (
        "🕵️ <b>ThreatScope Help</b>\n\n"
        "<b>General</b>\n"
        "/start - Start ThreatScope\n"
        "/help - Show available commands\n"
        "/about - About ThreatScope\n"
        "/version - Version information\n"
        "/privacy - Privacy Policy\n"
        "/terms - Terms of Use\n"
        "/disclaimer - Disclaimer\n\n"
        "<b>Cybersecurity News</b>\n"
        "/news - Latest cybersecurity news\n"
        "/hackernews - The Hacker News\n"
        "/bleepingcomputer - BleepingComputer\n"
        "/securityweek - SecurityWeek\n"
        "/sans - SANS Internet Storm Center\n"
        "/krebs - Krebs on Security\n"
        "/darkreading - Dark Reading\n"
        "/talos - Cisco Talos\n"
        "/cisa - CISA cybersecurity advisories\n\n"
        "<b>Intelligence & Alerts</b>\n"
        "/briefing - Daily security briefing\n"
        "/brefing - Alias for /briefing\n"
        "/threat - Threat of the day\n"
        "/alerts - Recent broadcast alerts\n"
        "/subscribe - Subscribe to intelligence alerts\n"
        "/unsubscribe - Unsubscribe from alerts\n"
        "/cves - Latest CVEs\n\n"
        "<b>Resources</b>\n"
        "/tools - Curated cybersecurity tools"
    )
    await update.effective_message.reply_text(message, parse_mode="HTML")
