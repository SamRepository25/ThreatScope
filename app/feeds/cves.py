import logging
import os
import time
from datetime import datetime, timedelta, timezone

import requests

logger = logging.getLogger(__name__)


class ProviderHTTPError(Exception):
    def __init__(self, status_code, provider="NVD"):
        self.status_code = status_code
        self.provider = provider
        super().__init__(f"{provider} returned HTTP {status_code}")


API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
RESULTS_PER_PAGE = 2000  # NVD API maximum page size.
REQUEST_TIMEOUT = 30
MAX_ATTEMPTS = 3
BACKOFF_SCHEDULE = [2, 5]
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_RETRY_AFTER = 30
# NVD permits at most a 120-day publication-date range per request.
DEFAULT_LOOKBACK_DAYS = 30
MAX_LOOKBACK_DAYS = 120
NVD_UNAUTHENTICATED_REQUEST_INTERVAL = 6.1


def _lookback_days():
    """Return a safe NVD publication window (NVD allows at most 120 days)."""
    try:
        days = int(os.getenv("THREATSCOPE_CVE_LOOKBACK_DAYS", DEFAULT_LOOKBACK_DAYS))
    except (TypeError, ValueError):
        days = DEFAULT_LOOKBACK_DAYS
    return max(1, min(days, MAX_LOOKBACK_DAYS))


def _request_page(params):
    """Request one NVD page with bounded retries."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(API_URL, params=params, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                logger.error("NVD returned an unexpected response format.")
                return None
            return payload
        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status not in RETRYABLE_STATUS_CODES:
                logger.warning("NVD request failed with non-retryable HTTP %s.", status)
                raise ProviderHTTPError(status or 502)

            wait = None
            if status == 429 and exc.response is not None:
                retry_after = exc.response.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = min(float(retry_after), MAX_RETRY_AFTER)
                    except ValueError:
                        pass
            if attempt == MAX_ATTEMPTS:
                break
            if wait is None:
                wait = BACKOFF_SCHEDULE[min(attempt - 1, len(BACKOFF_SCHEDULE) - 1)]
            logger.warning(
                "NVD returned HTTP %s (attempt %d/%d); retrying in %.1fs.",
                status, attempt, MAX_ATTEMPTS, wait,
            )
            time.sleep(wait)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            if attempt == MAX_ATTEMPTS:
                logger.error("NVD request failed after retries: %s", exc)
                break
            wait = BACKOFF_SCHEDULE[min(attempt - 1, len(BACKOFF_SCHEDULE) - 1)]
            logger.warning(
                "NVD request failed with %s (attempt %d/%d); retrying in %.1fs.",
                type(exc).__name__, attempt, MAX_ATTEMPTS, wait,
            )
            time.sleep(wait)
        except (ValueError, requests.exceptions.RequestException) as exc:
            logger.error("Unable to retrieve NVD CVE data: %s", exc)
            return None
        except Exception:
            logger.exception("Unexpected error while requesting NVD CVE data.")
            return None
    raise ProviderHTTPError(503, provider="NVD (retries exhausted)")


def _request_latest_cves():
    """Fetch every NVD record published in the configured recent date window.

    NVD caps each response at 2,000 records and unauthenticated requests are
    rate-limited. This walks every result page, then get_cves sorts the complete
    result set by publication timestamp so page order cannot hide newer CVEs.
    """
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=_lookback_days())
    params = {
        "pubStartDate": start.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "pubEndDate": now.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "resultsPerPage": RESULTS_PER_PAGE,
        "startIndex": 0,
    }

    all_vulnerabilities = []
    total_results = None
    while total_results is None or params["startIndex"] < total_results:
        if params["startIndex"]:
            # NVD's unauthenticated limit is five requests per 30 seconds.
            time.sleep(NVD_UNAUTHENTICATED_REQUEST_INTERVAL)

        payload = _request_page(params)
        if payload is None:
            # Do not silently present an incomplete page set as a complete feed.
            raise ProviderHTTPError(503, provider="NVD (incomplete paginated response)")

        page = payload.get("vulnerabilities", [])
        if not isinstance(page, list):
            logger.error("NVD response did not contain a valid vulnerabilities list.")
            return None

        all_vulnerabilities.extend(page)
        try:
            total_results = int(payload.get("totalResults", len(all_vulnerabilities)))
        except (TypeError, ValueError):
            logger.error("NVD returned an invalid totalResults value.")
            return None

        if not page:
            if params["startIndex"] < total_results:
                logger.error(
                    "NVD returned an empty page before all records were retrieved."
                )
                return None
            break
        params["startIndex"] += len(page)

    logger.info(
        "Fetched %d of %d NVD CVE records published in the last %d days.",
        len(all_vulnerabilities), total_results or 0, _lookback_days(),
    )
    return {"vulnerabilities": all_vulnerabilities, "totalResults": total_results}


def _english_description(cve):
    """Return the English CVE description when available."""
    descriptions = cve.get("descriptions", [])
    for description in descriptions:
        if description.get("lang") == "en" and description.get("value"):
            return description["value"]
    for description in descriptions:
        if description.get("value"):
            return description["value"]
    return "No description available"


def _cvss_details(metrics):
    """Return the highest-priority available CVSS score and severity."""
    for metric_name in (
        "cvssMetricV40",
        "cvssMetricV31",
        "cvssMetricV30",
        "cvssMetricV2",
    ):
        entries = metrics.get(metric_name, [])
        if not entries:
            continue
        metric = next(
            (entry for entry in entries if entry.get("type") == "Primary"),
            entries[0],
        )
        cvss_data = metric.get("cvssData", {})
        score = cvss_data.get("baseScore", "N/A")
        severity = (
            cvss_data.get("baseSeverity")
            or metric.get("baseSeverity")
            or "UNKNOWN"
        )
        return score, str(severity).upper()
    return "N/A", "UNSCORED"


def _parse_published(value):
    """Parse an NVD ISO-8601 timestamp for reliable chronological sorting."""
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return datetime.min.replace(tzinfo=timezone.utc)


def _format_published_date(value):
    if not value:
        return "Unknown"
    try:
        return _parse_published(value).strftime("%d %b %Y")
    except (TypeError, ValueError):
        return str(value)


def get_cves():
    """Return all CVEs published in the recent window, newest publication first.

    All severity levels are included, including records that have not yet
    received a CVSS score. The lookback window defaults to 30 days and can be
    set to any value from 1 to 120 with THREATSCOPE_CVE_LOOKBACK_DAYS.
    """
    data = _request_latest_cves()
    if data is None:
        return []

    vulnerabilities = data.get("vulnerabilities", [])
    if not isinstance(vulnerabilities, list):
        logger.error("NVD response did not contain a valid vulnerabilities list.")
        return []

    results = []
    for index, item in enumerate(vulnerabilities):
        try:
            cve = item["cve"]
            cve_id = cve["id"]
            metrics = cve.get("metrics", {})
            score, severity = _cvss_details(metrics)
            published_raw = cve.get("published")
            results.append({
                "id": cve_id,
                "description": _english_description(cve),
                "published": _format_published_date(published_raw),
                "published_timestamp": published_raw or "",
                "severity": severity,
                "score": score,
                "status": cve.get("vulnStatus", "Unknown"),
                "link": f"https://nvd.nist.gov/vuln/detail/{cve_id}",
                "_published_sort": _parse_published(published_raw),
            })
        except (KeyError, TypeError, AttributeError):
            logger.warning("Skipping malformed NVD CVE entry at index %d.", index, exc_info=True)

    results.sort(key=lambda item: item["_published_sort"], reverse=True)
    for item in results:
        item.pop("_published_sort", None)

    logger.info(
        "Returning %d CVE records, newest published: %s.",
        len(results),
        results[0]["id"] if results else "none",
    )
    return results
