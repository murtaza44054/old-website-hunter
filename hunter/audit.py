import re
import requests
from urllib.parse import urlparse, urljoin
from datetime import datetime

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; OldWebsiteHunter/1.0; +https://example.org/bot)"}
EMAIL_RE = re.compile(r"(?i)[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}")

def _normalise_url(url):
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url

def _fetch(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, allow_redirects=True)
        if "text/html" not in r.headers.get("content-type", "").lower():
            return "", r.url, r.status_code
        return r.text[:1_500_000], r.url, r.status_code
    except requests.RequestException:
        return "", url, None

def _domain_created(domain):
    # RDAP is a public registration-data protocol; some registries redact dates.
    try:
        r = requests.get(f"https://rdap.org/domain/{domain}", headers=HEADERS, timeout=12)
        if not r.ok:
            return ""
        data = r.json()
        dates = []
        for event in data.get("events", []):
            if event.get("eventAction") in ("registration", "registered"):
                dates.append(event.get("eventDate", ""))
        if dates:
            return dates[0][:10]
    except Exception:
        pass
    return ""

def _wayback(domain):
    try:
        params = {"url": domain, "output": "json", "fl": "timestamp,original,statuscode",
                  "filter": "statuscode:200", "collapse": "timestamp:4"}
        r = requests.get("https://web.archive.org/cdx/search/cdx", params=params,
                         headers=HEADERS, timeout=25)
        if not r.ok:
            return None, None, 0, ""
        rows = r.json()
        if len(rows) <= 1:
            return None, None, 0, ""
        stamps = [x[0] for x in rows[1:] if len(x) and len(x[0]) >= 4]
        years = [int(s[:4]) for s in stamps if s[:4].isdigit()]
        if not years:
            return None, None, 0, ""
        first, latest = min(years), max(years)
        wayback_url = f"https://web.archive.org/web/{max(stamps)}/{domain}"
        return first, latest, len(stamps), wayback_url
    except Exception:
        return None, None, 0, ""

def audit_website(url):
    if not url:
        return {
            "domain_created": "", "first_archive_year": None, "latest_archive_year": None,
            "archive_snapshot_count": 0, "age_signal": "No website listed",
            "emails": "", "wayback_url": "", "evidence_notes": "No website URL was listed in OpenStreetMap."
        }
    url = _normalise_url(url)
    parsed = urlparse(url)
    domain = parsed.netloc.lower().split(":")[0]
    if domain.startswith("www."):
        domain = domain[4:]
    html, final_url, status = _fetch(url)
    emails = set(EMAIL_RE.findall(html))
    # Look at a small number of common contact pages, only on the same domain.
    for path in ("/contact", "/contact-us", "/about"):
        if len(emails) >= 8:
            break
        page, _, _ = _fetch(urljoin(final_url or url, path))
        emails.update(EMAIL_RE.findall(page))
    emails = {e for e in emails if not e.lower().endswith((".png", ".jpg", ".webp", ".svg"))}
    created = _domain_created(domain)
    first, latest, count, wb_url = _wayback(domain)
    notes = []
    if status is not None:
        notes.append(f"Current site HTTP status: {status}.")
    if created:
        notes.append(f"Domain registration date reported by RDAP: {created}.")
    if first:
        notes.append(f"Wayback archive snapshots span {first}–{latest}; {count} sampled snapshots.")
    if not first:
        notes.append("No usable Wayback snapshot data returned.")
    if emails:
        notes.append("Email addresses extracted from publicly accessible pages; verify before use.")
    else:
        notes.append("No public email found on checked pages.")
    current_year = datetime.utcnow().year
    if first and current_year - first >= 10:
        signal = "Older web archive history (10+ years)"
    elif first and current_year - first >= 5:
        signal = "Older web archive history (5–9 years)"
    elif first:
        signal = "Archive history under 5 years"
    else:
        signal = "Insufficient age evidence"
    return {
        "domain_created": created,
        "first_archive_year": first,
        "latest_archive_year": latest,
        "archive_snapshot_count": count,
        "age_signal": signal,
        "emails": "; ".join(sorted(emails)),
        "wayback_url": wb_url,
        "evidence_notes": " ".join(notes),
        "http_status": status,
    }
