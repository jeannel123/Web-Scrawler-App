"""Scrapy settings for recursive discovery with Playwright stealth support."""

from __future__ import annotations

import json
import os
from pathlib import Path

from services.discovery.constants import BLOCKED_HOST_KEYWORDS


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().casefold() not in {"0", "false", "no", "off"}


def _get_csv(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


def _get_json_dict(name: str) -> dict:
    raw = os.getenv(name, "{}").strip() or "{}"
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _load_json_file(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


BOT_NAME = "datascrape_discovery"
BASE_DIR = Path(__file__).resolve().parents[2]
DISCOVERY_SCOPE_SEEDS_FILE = Path(
    os.getenv(
        "DISCOVERY_SCOPE_SEEDS_FILE",
        str(BASE_DIR / "config" / "discovery_scope_seeds.json"),
    )
)

SPIDER_MODULES = ["services.discovery.spiders"]
NEWSPIDER_MODULE = "services.discovery.spiders"

DISCOVERY_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
DISCOVERY_BLOCKED_HOST_KEYWORDS = BLOCKED_HOST_KEYWORDS

ROBOTSTXT_OBEY = False
COOKIES_ENABLED = False
TELNETCONSOLE_ENABLED = False

CONCURRENT_REQUESTS = _get_int("DISCOVERY_CONCURRENT_REQUESTS", 16)
CONCURRENT_REQUESTS_PER_DOMAIN = _get_int("DISCOVERY_CONCURRENT_REQUESTS_PER_DOMAIN", 4)
DOWNLOAD_TIMEOUT = 30
RETRY_TIMES = 4
DEPTH_LIMIT = _get_int("DISCOVERY_DEPTH_LIMIT", 3)
REDIRECT_ENABLED = True

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 0.5
AUTOTHROTTLE_MAX_DELAY = 10.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 3.0

HTTPCACHE_ENABLED = True
HTTPCACHE_EXPIRATION_SECS = 60 * 60 * 12
HTTPCACHE_DIR = ".cache/scrapy_http"
HTTPCACHE_IGNORE_HTTP_CODES = [401, 403, 404, 429, 500, 502, 503, 504]

REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
LOG_LEVEL = "INFO"

DEFAULT_REQUEST_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "no-cache",
    "DNT": "1",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": DISCOVERY_USER_AGENT,
}

DOWNLOAD_HANDLERS = {
    "http": "scrapy.core.downloader.handlers.http.HTTPDownloadHandler",
    "https": "scrapy.core.downloader.handlers.http.HTTPDownloadHandler",
}

DOWNLOADER_MIDDLEWARES = {
    "services.discovery.middlewares.GlobalProxyMiddleware": 350,
    "services.discovery.middlewares.PlaywrightStealthMiddleware": 540,
    "scrapy.downloadermiddlewares.useragent.UserAgentMiddleware": None,
    "scrapy.downloadermiddlewares.retry.RetryMiddleware": 550,
    "scrapy.downloadermiddlewares.redirect.RedirectMiddleware": 600,
}

PLAYWRIGHT_BROWSER_TYPE = "chromium"
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 35_000
PLAYWRIGHT_PROCESS_REQUEST_HEADERS = None
PLAYWRIGHT_MAX_CONTEXTS = _get_int("PLAYWRIGHT_MAX_CONTEXTS", 6)
PLAYWRIGHT_MAX_PAGES_PER_CONTEXT = _get_int("PLAYWRIGHT_MAX_PAGES_PER_CONTEXT", 2)
PLAYWRIGHT_LAUNCH_OPTIONS = {
    "headless": True,
    "args": [
        "--disable-blink-features=AutomationControlled",
        "--disable-features=AutomationControlled,IsolateOrigins,site-per-process",
        "--disable-dev-shm-usage",
        "--disable-background-networking",
        "--disable-renderer-backgrounding",
        "--no-first-run",
        "--no-default-browser-check",
        "--no-sandbox",
    ],
}
PLAYWRIGHT_CONTEXTS = {
    "default": {
        "user_agent": DISCOVERY_USER_AGENT,
        "viewport": {"width": 1440, "height": 900},
        "locale": "en-US",
        "timezone_id": "UTC",
        "color_scheme": "light",
        "ignore_https_errors": True,
        "java_script_enabled": True,
        "service_workers": "block",
    }
}

DISCOVERY_PROXY_POOL = _get_csv("DISCOVERY_PROXY_POOL")
DISCOVERY_USER_AGENT_ROTATION = _get_csv("DISCOVERY_USER_AGENT_ROTATION") or [
    DISCOVERY_USER_AGENT
]
DISCOVERY_PROXY_STICKY_SESSIONS = _get_bool("DISCOVERY_PROXY_STICKY_SESSIONS", True)
DISCOVERY_SCOPE_SEEDS = _load_json_file(DISCOVERY_SCOPE_SEEDS_FILE)
DISCOVERY_SCOPE_SEEDS.update(_get_json_dict("DISCOVERY_SCOPE_SEEDS"))
DISCOVERY_MAX_EXTERNAL_DOMAINS = _get_int("DISCOVERY_MAX_EXTERNAL_DOMAINS", 250)
DISCOVERY_MAX_URLS = _get_int("DISCOVERY_MAX_URLS", 500)
