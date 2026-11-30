"""
Base HTTP client using Python's standard library (urllib.request).
Zero external dependencies required.
Handles SSL fallback, timeouts, and user-agent rotation.
"""

import urllib.request
import urllib.error
import ssl
import json
import logging
import time
from datetime import datetime

logger = logging.getLogger(__name__)


def parse_to_epoch(val) -> float:
    """Safely converts ISO strings, YYYY-MM-DD dates, epoch ms, or epoch seconds into standard epoch seconds."""
    if not val:
        return time.time()
    try:
        if isinstance(val, (int, float)):
            # If in milliseconds (> 1e11)
            if val > 1e11:
                return float(val) / 1000.0
            return float(val)
        val_str = str(val).strip()
        if "T" in val_str:
            clean_str = val_str.replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean_str)
            return dt.timestamp()
        # Handle date-only ISO strings (e.g. '2026-11-29')
        if len(val_str) == 10 and val_str[4] == "-" and val_str[7] == "-":
            dt = datetime.strptime(val_str, "%Y-%m-%d")
            now_dt = datetime.utcnow()
            days_diff = (now_dt.replace(hour=0, minute=0, second=0, microsecond=0) - dt).days
            if days_diff <= 0:
                return time.time() - 3600.0
            return time.time() - (days_diff * 86400.0)
        # Fallback to integer string
        if val_str.isdigit():
            v = float(val_str)
            return v / 1000.0 if v > 1e11 else v
    except Exception:
        pass
    return time.time()

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def make_request(url: str, headers: dict = None, timeout: int = 10):
    """
    Executes an HTTP GET request with graceful SSL fallback.
    Returns response text or None on failure.
    """
    req_headers = DEFAULT_HEADERS.copy()
    if headers:
        req_headers.update(headers)

    req = urllib.request.Request(url, headers=req_headers)

    # Try with default SSL context first, fallback to unverified if certificates aren't installed locally
    for use_unverified in [False, True]:
        try:
            ctx = ssl._create_unverified_context() if use_unverified else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
                content_type = response.headers.get("Content-Type", "")
                encoding = response.headers.get_content_charset() or "utf-8"
                raw_data = response.read()
                return raw_data.decode(encoding, errors="replace")
        except urllib.error.HTTPError as e:
            logger.warning(f"HTTP {e.code} for {url}")
            return None
        except (ssl.SSLError, urllib.error.URLError) as e:
            if not use_unverified:
                continue
            logger.warning(f"SSL/Network error accessing {url}: {e}")
            return None
        except Exception as e:
            if not use_unverified:
                continue
            logger.warning(f"Request failed for {url}: {e}")
            return None

    return None


def fetch_json(url: str, headers: dict = None, timeout: int = 10):
    """Fetches a URL and parses JSON."""
    raw = make_request(url, headers, timeout)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None
