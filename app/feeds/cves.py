import logging
import time
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
RESULTS_PER_PAGE = 2000  # NVD API maximum page size.
REQUEST_TIMEOUT = 20
MAX_ATTEMPTS = 3
BACKOFF_SCHEDULE = [2, 5]
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_RETRY_AFTER = 30


def _request_latest_cves():
    """Fetch the newest NVD records in one maximum-sized page.

    NVD's API caps resultsPerPage at 2,000. This deliberately fetches the
    newest page in one request rather than making many unauthenticated
    requests that can hit NVD's strict rate limit.
    """
    params = {
        "resultsPerPage": RESULTS_PER_PAGE,
        "startIndex": 0,
    }

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(
                API_URL,
                params=params,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict):
                logger.error("NVD returned an unexpected response format.")
                return None

            return payload

        except requests.exceptions.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status not in RETRYABLE_STATUS_CODES:
                logger.warning(
                    "NVD request failed with non-retryable HTTP %s.",
                    status,
                )
                return None

            wait = None
            if status == 429 and exc.response is not None:
                retry_after = exc.response.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = min(float(retry_after), MAX_RETRY_AFTER)
                    except ValueError:
                        wait = None

            if attempt == MAX_ATTEMPTS:
                break

            if wait is None:
                wait = BACKOFF_SCHEDULE[min(attempt - 1, len(BACKOFF_SCHEDULE) - 1)]

            logger.warning(
                "NVD returned HTTP %s (attempt %d/%d); retrying in %.1fs.",
                status,
                attempt,
                MAX_ATTEMPTS,
                wait,
            )
            time.sleep(wait)

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            if attempt == MAX_ATTEMPTS:
                logger.error("NVD request failed after retries: %s", exc)
                break

            wait = BACKOFF_SCHEDULE[min(attempt - 1, len(BACKOFF_SCHEDULE) - 1)]
            logger.warning(
                "NVD request failed with %s (attempt %d/%d); retrying in %.1fs.",
                type(exc).__name__,
                attempt,
                MAX_ATTEMPTS,
                wait,
            )
            time.sleep(wait)

        except (ValueError, requests.exceptions.RequestException) as exc:
            logger.error("Unable to retrieve NVD CVE data: %s", exc)
            return None

        except Exception:
            logger.exception("Unexpected error while requesting NVD CVE data.")
            return None

    return None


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

        # Prefer the CNA's primary metric when NVD supplies multiple metrics.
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


def _format_published_date(value):
    if not value:
        return "Unknown"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d %b %Y")
    except (TypeError, ValueError):
        return str(value)


def get_cves():
    """Fetch up to the 2,000 newest CVE records from the official NVD API.

    No CVSS threshold is applied: Critical, High, Medium, Low, and unscored
    records are all retained. The NVD API's maximum page size is 2,000.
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

            results.append(
                {
                    "id": cve_id,
                    "description": _english_description(cve),
                    "published": _format_published_date(cve.get("published")),
                    "severity": severity,
                    "score": score,
                    "status": cve.get("vulnStatus", "Unknown"),
                    "link": f"https://nvd.nist.gov/vuln/detail/{cve_id}",
                }
            )
        except (KeyError, TypeError, AttributeError):
            logger.warning(
                "Skipping malformed NVD CVE entry at index %d.",
                index,
                exc_info=True,
            )

    logger.info(
        "Retrieved %d CVE records from NVD (API total: %s).",
        len(results),
        data.get("totalResults", "unknown"),
    )
    return results
