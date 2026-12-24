import ipaddress
import re
import requests
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse, urljoin
from datetime import datetime

HEADERS = {"User-Agent": "OldWebsiteHunter/1.0 (+https://github.com/murtaza44054/old-website-hunter)"}
EMAIL_RE = re.compile(r"(?i)[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}")
REDIRECT_STATUSES = {301, 302, 303, 307, 308}


class UnsafeWebsiteError(ValueError):
    pass


class _HomepageMetadataParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.has_viewport = False
        self.title_parts = []
        self._inside_title = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "title":
            self._inside_title = True
        elif tag.lower() == "meta":
            values = dict(attrs)
            if (values.get("name") or "").lower() == "viewport":
                self.has_viewport = True

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self._inside_title = False

    def handle_data(self, data):
        if self._inside_title:
            self.title_parts.append(data)


def _homepage_review_signals(html, final_url, status):
    if status is None:
        https_status = "Unavailable"
    else:
        https_status = "HTTPS" if urlparse(final_url).scheme.lower() == "https" else "HTTP"

    if not html:
        return {
            "https_status": https_status,
            "mobile_viewport_status": "Not checked",
            "page_title_status": "Not checked",
        }

    parser = _HomepageMetadataParser()
    parser.feed(html)
    return {
        "https_status": https_status,
        "mobile_viewport_status": "Present" if parser.has_viewport else "Missing",
        "page_title_status": "Present" if "".join(parser.title_parts).strip() else "Missing",
    }


def _normalise_url(url):
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _validate_public_url(url):
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise UnsafeWebsiteError("Invalid website URL.") from exc
    if (
        parsed.scheme.lower() not in ("http", "https")
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise UnsafeWebsiteError("Only public HTTP(S) websites can be checked.")

    try:
        addresses = {ipaddress.ip_address(hostname)}
    except ValueError:
        try:
            results = socket.getaddrinfo(
                hostname, port or (443 if parsed.scheme.lower() == "https" else 80),
                type=socket.SOCK_STREAM,
            )
            addresses = {ipaddress.ip_address(result[4][0]) for result in results}
        except (OSError, ValueError) as exc:
            raise UnsafeWebsiteError("Website hostname could not be resolved.") from exc

    if not addresses or any(not address.is_global for address in addresses):
        raise UnsafeWebsiteError("Website must resolve only to public IP addresses.")
    return url


def _fetch(url):
    current_url = url
    for _ in range(6):
        _validate_public_url(current_url)
        try:
            r = requests.get(current_url, headers=HEADERS, timeout=15, allow_redirects=False)
        except requests.RequestException:
            return "", current_url, None
        if r.status_code in REDIRECT_STATUSES and r.headers.get("location"):
            next_url = urljoin(current_url, r.headers["location"])
            r.close()
            current_url = next_url
            continue
        if "text/html" not in r.headers.get("content-type", "").lower():
            return "", current_url, r.status_code
        return r.text[:1_500_000], current_url, r.status_code
    return "", current_url, None

def _domain_created(domain):
    # RDAP is a public registration-data protocol; some registries redact dates.
    try:
        r = requests.get(f"https://rdap.org/domain/{domain}", headers=HEADERS, timeout=12)
    except requests.RequestException:
        return "", "Unavailable"
    if r.status_code == 404:
        return "", "No registration data"
    if not r.ok:
        return "", "Unavailable"
    try:
        data = r.json()
    except (requests.RequestException, ValueError):
        return "", "Unavailable"
    if not isinstance(data, dict):
        return "", "Unavailable"
    events = data.get("events", [])
    if not isinstance(events, list):
        return "", "Unavailable"
    dates = [
        event["eventDate"]
        for event in events
        if isinstance(event, dict)
        and event.get("eventAction") in ("registration", "registered")
        and isinstance(event.get("eventDate"), str)
        and event["eventDate"]
    ]
    if dates:
        return dates[0][:10], "Found"
    return "", "No registration date reported"

def _wayback(domain):
    try:
        params = {"url": domain, "output": "json", "fl": "timestamp,original,statuscode",
                  "filter": "statuscode:200", "collapse": "timestamp:4"}
        r = requests.get("https://web.archive.org/cdx/search/cdx", params=params,
                         headers=HEADERS, timeout=25)
    except requests.RequestException:
        return None, None, 0, "", "Unavailable"
    if not r.ok:
        return None, None, 0, "", "Unavailable"
    try:
        rows = r.json()
    except (requests.RequestException, ValueError):
        return None, None, 0, "", "Unavailable"
    if not isinstance(rows, list):
        return None, None, 0, "", "Unavailable"
    if len(rows) <= 1:
        return None, None, 0, "", "No snapshots found"
    stamps = [
        row[0] for row in rows[1:]
        if isinstance(row, (list, tuple))
        and row
        and isinstance(row[0], str)
        and len(row[0]) >= 4
    ]
    years = [int(stamp[:4]) for stamp in stamps if stamp[:4].isdigit()]
    if not years:
        return None, None, 0, "", "No usable snapshot dates"
    first, latest = min(years), max(years)
    wayback_url = f"https://web.archive.org/web/{max(stamps)}/{domain}"
    return first, latest, len(stamps), wayback_url, "Found"

def audit_website(url):
    if not url:
        return {
            "domain_created": "", "first_archive_year": None, "latest_archive_year": None,
            "archive_snapshot_count": 0, "age_signal": "No website listed",
            "emails": "", "wayback_url": "",
            "evidence_notes": "No website URL was listed in OpenStreetMap.",
            "http_status": None, "homepage_check_status": "Not checked",
            "https_status": "Not checked", "rdap_status": "Not checked",
            "wayback_status": "Not checked",
            "mobile_viewport_status": "Not checked", "page_title_status": "Not checked"
        }
    url = _normalise_url(url)
    try:
        parsed = urlparse(url)
        domain = (parsed.hostname or "").lower()
    except ValueError:
        domain = ""
    if domain.startswith("www."):
        domain = domain[4:]
    blocked_target = False
    try:
        html, final_url, status = _fetch(url)
    except UnsafeWebsiteError:
        html, final_url, status = "", url, None
        blocked_target = True
    review_signals = _homepage_review_signals(html, final_url, status)
    if blocked_target:
        review_signals["https_status"] = "Not checked"
    emails = set(EMAIL_RE.findall(html))
    blocked_contact_pages = 0
    # Look at a small number of common contact pages, only on the same domain.
    for path in ("/contact", "/contact-us", "/about"):
        if len(emails) >= 8:
            break
        try:
            page, _, _ = _fetch(urljoin(final_url or url, path))
        except UnsafeWebsiteError:
            blocked_contact_pages += 1
            continue
        emails.update(EMAIL_RE.findall(page))
    emails = {e for e in emails if not e.lower().endswith((".png", ".jpg", ".webp", ".svg"))}
    if blocked_target or not domain:
        created, rdap_status = "", "Not checked"
        first, latest, count, wb_url, wayback_status = None, None, 0, "", "Not checked"
    else:
        created, rdap_status = _domain_created(domain)
        first, latest, count, wb_url, wayback_status = _wayback(domain)
    notes = []
    if blocked_target:
        notes.append("Homepage check blocked because the target was not a public HTTP(S) website.")
    elif status is not None:
        notes.append(f"Current site HTTP status: {status}.")
    else:
        notes.append("Homepage request unavailable.")
    if blocked_contact_pages:
        notes.append("Some contact-page URLs were blocked because they did not resolve to a public address.")
    if created:
        notes.append(f"Domain registration date reported by RDAP: {created}.")
    else:
        notes.append(f"RDAP lookup: {rdap_status}.")
    if first:
        notes.append(f"Wayback archive snapshots span {first}–{latest}; {count} sampled snapshots.")
    else:
        notes.append(f"Wayback lookup: {wayback_status}.")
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
        "homepage_check_status": (
            "Blocked: non-public target" if blocked_target
            else f"HTTP {status}" if status is not None
            else "Unavailable"
        ),
        "rdap_status": rdap_status,
        "wayback_status": wayback_status,
        **review_signals,
    }
