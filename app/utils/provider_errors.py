import logging

import httpx
import requests
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut

logger = logging.getLogger(__name__)

class ProviderHTTPError(Exception):
    """HTTP failure returned by an upstream intelligence provider."""

    def __init__(self, status_code, provider="external provider"):
        self.status_code = status_code
        self.provider = provider
        super().__init__(f"{provider} returned HTTP {status_code}")

HTTP_MESSAGES = {
    403: "The external provider denied access to this information (HTTP 403).",
    404: "The requested information was not found at the external provider (HTTP 404).",
    429: "The external provider is receiving too many requests (HTTP 429). Please wait and try again.",
    500: "The external provider encountered an internal error (HTTP 500). Please try again later.",
    502: "The external provider returned a bad gateway response (HTTP 502). Please try again shortly.",
    503: "The external provider is temporarily unavailable (HTTP 503). Please try again later.",
    504: "The external provider timed out (HTTP 504). Please try again shortly.",
}


def http_status_from_exception(error):
    response = getattr(error, "response", None)
    return getattr(error, "status_code", None) or getattr(response, "status_code", None)


def user_message_for_error(error, provider="external provider"):
    """Return a safe, actionable message without exposing internal details."""
    if isinstance(error, RetryAfter):
        seconds = getattr(error, "retry_after", 0)
        return f"⏳ Telegram is rate limiting requests. Please try again in about {seconds} seconds."
    if isinstance(error, TimedOut):
        return "⏱️ The request timed out while contacting Telegram. Please try again."
    if isinstance(error, Forbidden):
        return "🚫 Telegram denied this action. Check that the bot can message you and that you have not blocked it."
    if isinstance(error, BadRequest):
        return "⚠️ Telegram could not process that message. Please check the command and try again."
    if isinstance(error, (requests.exceptions.Timeout, httpx.TimeoutException)):
        return f"⏱️ {provider} timed out. Please try again shortly."
    if isinstance(error, (requests.exceptions.ConnectionError, httpx.ConnectError, NetworkError)):
        return f"🌐 ThreatScope could not connect to {provider}. Check your connection or try again shortly."

    status = http_status_from_exception(error)
    if status in HTTP_MESSAGES:
        return f"⚠️ {HTTP_MESSAGES[status]}"
    if status:
        return f"⚠️ {provider} returned HTTP {status}. Please try again later."
    return "⚠️ ThreatScope encountered an unexpected error while processing your request. Please try again later."
