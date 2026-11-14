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

logger = logging.getLogger(__name__)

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
        except ssl.SSLError:
            if not use_unverified:
                continue
            logger.warning(f"SSL error accessing {url}")
            return None
        except urllib.error.HTTPError as e:
            logger.warning(f"HTTP {e.code} for {url}")
            return None
        except Exception as e:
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
