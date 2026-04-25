from __future__ import annotations

import gzip
import hashlib
import json
import logging
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from scrapy.crawler import CrawlerProcess
from scrapy.settings import Settings

from services.discovery.constants import BLOCKED_HOST_KEYWORDS, PLAYWRIGHT_PATH_HINTS
from services.discovery.spiders.universal_spider import UniversalCrawlSpider


logger = logging.getLogger(__name__)


@dataclass(slots=True)
class DiscoveryScope:
    country: str
    industry: str
    seed_domains: list[str] = field(default_factory=list)
    seed_urls: list[str] = field(default_factory=list)
    max_urls: int = 500
    max_external_domains: int = 250
    crawl_recursively: bool = True
    blocked_host_keywords: list[str] = field(default_factory=list)


class DiscoveryService:
    """Discover crawl candidates via robots.txt, sitemap.xml, and recursive crawl."""

    DEFAULT_SITEMAP_PATHS = (
        "/sitemap.xml",
        "/sitemap_index.xml",
        "/sitemap-index.xml",
        "/sitemaps.xml",
    )
    REQUEST_TIMEOUT = 15
    CACHE_TTL_SECONDS = 60 * 60 * 12

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        scrapy_settings_module: str = "services.discovery.settings",
    ):
        self.cache_dir = Path(cache_dir or ".cache/discovery")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.scrapy_settings_module = scrapy_settings_module

    def discover(self, scope: DiscoveryScope) -> dict:
        logger.info(
            "Discovery started for country=%s industry=%s seed_domains=%s seed_urls=%s",
            scope.country,
            scope.industry,
            scope.seed_domains,
            scope.seed_urls,
        )
        normalized_scope = self._with_defaults(scope)
        scope_key = self._scope_key(normalized_scope)
        cached = self._load_cache(scope_key)
        if cached is not None:
            logger.info("Discovery cache hit for scope_key=%s", scope_key)
            return cached

        seed_urls = self._discover_seed_urls(normalized_scope)
        crawl_records: list[dict] = []
        if normalized_scope.crawl_recursively and seed_urls:
            try:
                crawl_records = self._crawl_web_graph(normalized_scope, seed_urls)
            except Exception:
                logger.exception(
                    "Recursive discovery crawl failed; returning sitemap discovery only."
                )
                crawl_records = []

        discovered_urls = self._rank_urls(
            seed_urls + [record.get("url", "") for record in crawl_records],
            normalized_scope,
        )
        logger.info(
            "Discovery completed with seed_urls=%s crawl_records=%s discovered_urls=%s",
            len(seed_urls),
            len(crawl_records),
            len(discovered_urls),
        )
        result = {
            "scope": {
                "country": normalized_scope.country,
                "industry": normalized_scope.industry,
                "seed_domains": normalized_scope.seed_domains,
            },
            "seed_urls": seed_urls,
            "crawl_records": crawl_records,
            "discovered_urls": discovered_urls,
        }
        self._save_cache(scope_key, result)
        return result

    def _discover_seed_urls(self, scope: DiscoveryScope) -> list[str]:
        seeds = list(scope.seed_urls)
        for domain in scope.seed_domains:
            seeds.extend(self._discover_domain_urls(domain, scope))
        return self._rank_urls(seeds, scope)

    def _discover_domain_urls(self, domain: str, scope: DiscoveryScope) -> list[str]:
        base_url = self._normalize_domain(domain)
        urls = [
            base_url,
            urljoin(base_url, "/"),
            urljoin(base_url, "/about"),
            urljoin(base_url, "/contact"),
            urljoin(base_url, "/company"),
        ]

        robots_text = self._download_text(urljoin(base_url, "/robots.txt"))
        sitemap_urls = self._extract_sitemap_urls(robots_text, base_url)
        if not sitemap_urls:
            sitemap_urls = [urljoin(base_url, path) for path in self.DEFAULT_SITEMAP_PATHS]

        for sitemap_url in sitemap_urls:
            urls.extend(self._walk_sitemap(sitemap_url, scope))

        return self._rank_urls(urls, scope)

    def _extract_sitemap_urls(self, robots_text: str | None, base_url: str) -> list[str]:
        if not robots_text:
            return []

        discovered = []
        for line in robots_text.splitlines():
            if not line.lower().startswith("sitemap:"):
                continue
            sitemap_url = line.split(":", 1)[1].strip()
            if sitemap_url:
                discovered.append(urljoin(base_url, sitemap_url))
        return discovered

    def _walk_sitemap(self, sitemap_url: str, scope: DiscoveryScope) -> list[str]:
        xml_text = self._download_text(sitemap_url)
        if not xml_text:
            return []

        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []

        namespace = self._namespace(root.tag)
        sitemap_index_tag = f"{{{namespace}}}sitemap" if namespace else "sitemap"
        url_tag = f"{{{namespace}}}url" if namespace else "url"
        loc_tag = f"{{{namespace}}}loc" if namespace else "loc"

        discovered: list[str] = []
        for sitemap_entry in root.findall(f".//{sitemap_index_tag}"):
            loc = sitemap_entry.findtext(loc_tag)
            if loc:
                discovered.extend(self._walk_sitemap(loc.strip(), scope))

        for url_entry in root.findall(f".//{url_tag}"):
            loc = url_entry.findtext(loc_tag)
            if not loc:
                continue
            normalized = loc.strip()
            if self._is_allowed_seed_url(normalized, scope):
                discovered.append(normalized)
            if len(discovered) >= scope.max_urls:
                break

        return self._rank_urls(discovered, scope)

    def _crawl_web_graph(self, scope: DiscoveryScope, seed_urls: list[str]) -> list[dict]:
        collector: list[dict] = []
        settings = Settings()
        settings.setmodule(__import__(self.scrapy_settings_module, fromlist=["*"]))
        settings.set("DISCOVERY_MAX_URLS", scope.max_urls)
        settings.set("DISCOVERY_MAX_EXTERNAL_DOMAINS", scope.max_external_domains)

        process = CrawlerProcess(settings=settings)
        process.crawl(
            UniversalCrawlSpider,
            seed_urls=seed_urls,
            seed_domains=scope.seed_domains,
            scope_keywords=self._scope_keywords(scope),
            blocked_host_keywords=scope.blocked_host_keywords,
            collector=collector,
            max_urls=scope.max_urls,
            max_external_domains=scope.max_external_domains,
        )
        process.start(stop_after_crawl=True, install_signal_handlers=False)
        return collector

    def _scope_keywords(self, scope: DiscoveryScope) -> list[str]:
        country = scope.country.strip().casefold()
        industry = scope.industry.strip().casefold()
        return [
            country,
            industry,
            country.replace(" ", "-"),
            country.replace(" ", ""),
            industry.replace(" ", "-"),
            industry.replace(" ", ""),
        ]

    def _rank_urls(self, urls: list[str], scope: DiscoveryScope) -> list[str]:
        candidates = []
        for url in self._dedupe_urls(urls):
            if not self._is_allowed_seed_url(url, scope):
                continue
            candidates.append((self._url_score(url, scope), url))

        candidates.sort(key=lambda item: (-item[0], item[1]))
        return [url for _, url in candidates[: scope.max_urls]]

    def _url_score(self, url: str, scope: DiscoveryScope) -> int:
        parsed = urlparse(url)
        hostname = parsed.netloc.casefold().removeprefix("www.")
        path = parsed.path.casefold()
        score = 0
        if hostname in set(scope.seed_domains):
            score += 5
        if any(keyword in url.casefold() for keyword in self._scope_keywords(scope)):
            score += 8
        if any(hint in path for hint in PLAYWRIGHT_PATH_HINTS):
            score += 4
        if path in {"", "/"}:
            score += 2
        return score

    def _is_allowed_seed_url(self, url: str, scope: DiscoveryScope) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            return False
        if parsed.path.casefold().endswith(
            (".css", ".csv", ".gif", ".jpg", ".jpeg", ".js", ".json", ".pdf", ".png", ".svg", ".xml", ".zip")
        ):
            return False
        return not self._is_blocked_host(url, scope)

    def _download_text(self, url: str) -> str | None:
        request = Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept-Encoding": "gzip, deflate",
            },
        )
        try:
            with urlopen(request, timeout=self.REQUEST_TIMEOUT) as response:
                payload = response.read()
                encoding = response.headers.get("Content-Encoding", "")
        except Exception:
            return None

        if encoding == "gzip":
            payload = gzip.decompress(payload)

        return payload.decode("utf-8", errors="ignore")

    def _normalize_domain(self, domain: str) -> str:
        value = domain.strip()
        if not value.startswith(("http://", "https://")):
            value = f"https://{value}"
        parsed = urlparse(value)
        return f"{parsed.scheme}://{parsed.netloc}"

    def _is_blocked_host(self, url: str, scope: DiscoveryScope) -> bool:
        hostname = urlparse(url).netloc.casefold().removeprefix("www.")
        if not hostname:
            return False
        return any(keyword in hostname for keyword in scope.blocked_host_keywords)

    def _with_defaults(self, scope: DiscoveryScope) -> DiscoveryScope:
        blocked = [
            keyword.casefold().strip()
            for keyword in (scope.blocked_host_keywords or BLOCKED_HOST_KEYWORDS)
            if keyword and keyword.strip()
        ]

        normalized_seed_domains: list[str] = []
        for domain in scope.seed_domains:
            hostname = (
                urlparse(self._normalize_domain(domain)).netloc.casefold().removeprefix("www.")
            )
            if not hostname or any(keyword in hostname for keyword in blocked):
                continue
            if hostname not in normalized_seed_domains:
                normalized_seed_domains.append(hostname)

        normalized_seed_urls = [
            url
            for url in self._dedupe_urls(scope.seed_urls)
            if self._is_allowed_seed_url(
                url,
                DiscoveryScope(
                    country=scope.country,
                    industry=scope.industry,
                    blocked_host_keywords=blocked,
                ),
            )
        ]

        return DiscoveryScope(
            country=scope.country,
            industry=scope.industry,
            seed_domains=normalized_seed_domains,
            seed_urls=normalized_seed_urls,
            max_urls=scope.max_urls,
            max_external_domains=scope.max_external_domains,
            crawl_recursively=scope.crawl_recursively,
            blocked_host_keywords=blocked,
        )

    def _namespace(self, tag: str) -> str:
        if tag.startswith("{") and "}" in tag:
            return tag[1:].split("}", 1)[0]
        return ""

    def _dedupe_urls(self, urls: list[str]) -> list[str]:
        seen = set()
        deduped = []
        for url in urls:
            normalized = url.strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            deduped.append(normalized)
        return deduped

    def _scope_key(self, scope: DiscoveryScope) -> str:
        raw = (
            f"{scope.country.casefold()}::{scope.industry.casefold()}::"
            f"{','.join(sorted(scope.seed_domains))}::{','.join(sorted(scope.seed_urls))}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _cache_file(self, scope_key: str) -> Path:
        return self.cache_dir / f"{scope_key}.json"

    def _load_cache(self, scope_key: str) -> dict | None:
        cache_file = self._cache_file(scope_key)
        if not cache_file.exists():
            return None
        try:
            payload = json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if time.time() - payload.get("timestamp", 0) > self.CACHE_TTL_SECONDS:
            return None
        data = payload.get("data")
        if not data:
            return None
        if not data.get("seed_urls") and not data.get("crawl_records") and not data.get("discovered_urls"):
            return None
        return data

    def _save_cache(self, scope_key: str, data: dict) -> None:
        if not data.get("seed_urls") and not data.get("crawl_records") and not data.get("discovered_urls"):
            return
        payload = {"timestamp": time.time(), "data": data}
        self._cache_file(scope_key).write_text(
            json.dumps(payload, indent=2),
            encoding="utf-8",
        )
