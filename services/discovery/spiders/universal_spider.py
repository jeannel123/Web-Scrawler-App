from __future__ import annotations

from urllib.parse import urlparse

import scrapy
from scrapy.linkextractors import LinkExtractor
from scrapy.spiders import CrawlSpider, Rule

from services.discovery.constants import BLOCKED_HOST_KEYWORDS, PLAYWRIGHT_PATH_HINTS


class UniversalCrawlSpider(CrawlSpider):
    """
    Recursive discovery spider that keeps crawling within a discovered site even
    when the URL itself does not contain the scope keywords.
    """

    name = "universal_discovery"
    rules = (
        Rule(
            LinkExtractor(
                unique=True,
                canonicalize=True,
                deny_extensions={
                    "7z",
                    "apk",
                    "css",
                    "csv",
                    "doc",
                    "docx",
                    "gif",
                    "jpg",
                    "jpeg",
                    "js",
                    "json",
                    "mp3",
                    "mp4",
                    "pdf",
                    "png",
                    "svg",
                    "webp",
                    "woff",
                    "woff2",
                    "xls",
                    "xlsx",
                    "zip",
                },
            ),
            callback="parse_discovered",
            follow=True,
            process_links="_process_links",
            process_request="_process_request",
        ),
    )

    custom_settings = {"DEPTH_PRIORITY": 1}

    def __init__(
        self,
        seed_urls: list[str] | None = None,
        seed_domains: list[str] | None = None,
        scope_keywords: list[str] | None = None,
        blocked_host_keywords: list[str] | tuple[str, ...] | None = None,
        collector: list[dict] | None = None,
        max_urls: int = 500,
        max_external_domains: int = 250,
        *args,
        **kwargs,
    ):
        self.start_urls = list(seed_urls or [])
        self.seed_domains = {
            self._hostname(url) for url in (seed_urls or []) if self._hostname(url)
        }
        self.seed_domains.update(
            self._hostname(domain) for domain in (seed_domains or []) if domain
        )
        self.scope_keywords = [
            keyword.casefold().strip()
            for keyword in (scope_keywords or [])
            if keyword and keyword.strip()
        ]
        self.blocked_host_keywords = {
            keyword.casefold().strip()
            for keyword in (blocked_host_keywords or BLOCKED_HOST_KEYWORDS)
            if keyword and keyword.strip()
        }
        self.collector = collector if collector is not None else []
        self.max_urls = int(max_urls)
        self.max_external_domains = int(max_external_domains)
        self.seen_urls: set[str] = set()
        self.external_domains: set[str] = set()
        super().__init__(*args, **kwargs)

    def start_requests(self):
        for url in self.start_urls:
            if not self._is_allowed_url(url):
                continue
            yield scrapy.Request(url, meta=self._request_meta(url), dont_filter=False)

    def parse_start_url(self, response):
        yield from self._emit_discovery(response, source="seed")

    def parse_discovered(self, response):
        yield from self._emit_discovery(response, source="crawl")

    def _emit_discovery(self, response, source: str):
        url = response.url
        if url in self.seen_urls or len(self.seen_urls) >= self.max_urls:
            return
        if not self._is_allowed_url(url):
            return

        self.seen_urls.add(url)
        domain = self._hostname(url)
        is_external = domain not in self.seed_domains
        if is_external:
            self.external_domains.add(domain)

        title = response.css("title::text").get(default="").strip()
        snippet = " ".join(
            chunk.strip()
            for chunk in response.css("body ::text").getall()[:40]
            if chunk and chunk.strip()
        )
        matched_scope = self._matches_scope(url, title, snippet)

        record = {
            "url": url,
            "domain": domain,
            "source": source,
            "status": response.status,
            "title": title,
            "depth": response.meta.get("depth", 0),
            "external": is_external,
            "matched_scope": matched_scope,
            "referer": response.request.headers.get("Referer", b"").decode(
                "utf-8",
                "ignore",
            ),
        }
        self.collector.append(record)
        yield record

    def _process_links(self, links):
        filtered = []
        pending_external_domains = set()
        for link in links:
            if link.url in self.seen_urls:
                continue
            if not self._is_allowed_url(link.url):
                continue

            domain = self._hostname(link.url)
            is_external = domain not in self.seed_domains
            if is_external:
                if not self._should_follow_external(link.url):
                    continue
                if domain not in self.external_domains:
                    pending_external_domains.add(domain)
                    if (
                        len(self.external_domains) + len(pending_external_domains)
                        > self.max_external_domains
                    ):
                        pending_external_domains.remove(domain)
                        continue

            filtered.append(link)
            if len(self.seen_urls) + len(filtered) >= self.max_urls:
                break
        return filtered

    def _process_request(self, request, response):
        request.meta.update(self._request_meta(request.url))
        return request

    def _request_meta(self, url: str) -> dict:
        return {
            "handle_httpstatus_all": True,
        }

    def _requires_playwright(self, url: str) -> bool:
        lowered = url.casefold()
        return any(marker in lowered for marker in PLAYWRIGHT_PATH_HINTS)

    def _should_follow_external(self, url: str) -> bool:
        return self._matches_scope(url)

    def _matches_scope(self, *values: str) -> bool:
        if not self.scope_keywords:
            return True
        haystack = " ".join(value for value in values if value).casefold()
        return any(keyword in haystack for keyword in self.scope_keywords)

    def _is_allowed_url(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            return False
        hostname = self._hostname(url)
        if not hostname:
            return False
        return not any(keyword in hostname for keyword in self.blocked_host_keywords)

    def _hostname(self, url: str) -> str:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        return parsed.netloc.casefold().removeprefix("www.")
