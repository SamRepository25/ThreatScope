from datetime import datetime, timezone

from app.feeds import cves


def _record(cve_id, published, severity=None):
    metrics = {}
    if severity:
        metrics["cvssMetricV31"] = [{
            "type": "Primary",
            "cvssData": {"baseScore": 7.5, "baseSeverity": severity},
        }]
    return {
        "cve": {
            "id": cve_id,
            "published": published,
            "descriptions": [{"lang": "en", "value": f"Description for {cve_id}"}],
            "metrics": metrics,
        }
    }


def test_get_cves_sorts_newest_publication_first_and_keeps_unscored(monkeypatch):
    monkeypatch.setattr(cves, "_request_latest_cves", lambda: {
        "vulnerabilities": [
            _record("CVE-2026-0001", "2026-12-01T10:00:00.000Z", "HIGH"),
            _record("CVE-2026-0003", "2026-12-09T12:00:00.000Z"),
            _record("CVE-2026-0002", "2026-12-05T08:00:00.000Z", "LOW"),
        ],
        "totalResults": 3,
    })

    results = cves.get_cves()

    assert [item["id"] for item in results] == [
        "CVE-2026-0003",
        "CVE-2026-0002",
        "CVE-2026-0001",
    ]
    assert [item["severity"] for item in results] == ["UNSCORED", "LOW", "HIGH"]
    assert results[0]["published"] == "09 Dec 2026"
    assert all("published_timestamp" in item for item in results)


def test_request_latest_cves_fetches_every_page(monkeypatch):
    pages = [
        {
            "totalResults": 3,
            "vulnerabilities": [_record("CVE-2026-0001", "2026-12-01T00:00:00Z"),
                                _record("CVE-2026-0002", "2026-12-02T00:00:00Z")],
        },
        {
            "totalResults": 3,
            "vulnerabilities": [_record("CVE-2026-0003", "2026-12-03T00:00:00Z")],
        },
    ]
    calls = []

    def fake_request_page(params):
        calls.append(dict(params))
        return pages[len(calls) - 1]

    monkeypatch.setattr(cves, "_request_page", fake_request_page)
    monkeypatch.setattr(cves, "RESULTS_PER_PAGE", 2)
    monkeypatch.setattr(cves.time, "sleep", lambda _seconds: None)
    monkeypatch.setenv("THREATSCOPE_CVE_LOOKBACK_DAYS", "30")

    result = cves._request_latest_cves()

    assert len(result["vulnerabilities"]) == 3
    assert [call["startIndex"] for call in calls] == [0, 2]
    assert all("pubStartDate" in call and "pubEndDate" in call for call in calls)
    assert all(call["resultsPerPage"] == 2 for call in calls)


def test_lookback_days_is_limited_to_nvd_maximum(monkeypatch):
    monkeypatch.setenv("THREATSCOPE_CVE_LOOKBACK_DAYS", "365")
    assert cves._lookback_days() == cves.MAX_LOOKBACK_DAYS

    monkeypatch.setenv("THREATSCOPE_CVE_LOOKBACK_DAYS", "invalid")
    assert cves._lookback_days() == cves.DEFAULT_LOOKBACK_DAYS


def test_parse_published_handles_timezone_and_invalid_values():
    parsed = cves._parse_published("2026-12-09T12:00:00+05:30")
    assert parsed == datetime(2026, 12, 9, 6, 30, tzinfo=timezone.utc)
    assert cves._parse_published("not-a-date") == datetime.min.replace(tzinfo=timezone.utc)
