from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote_plus, unquote, urljoin, urlparse
from urllib.request import Request, urlopen

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import Page, async_playwright
from scrapy import Selector

try:
    from playwright_stealth import stealth_async
except ImportError:  # pragma: no cover - optional dependency
    stealth_async = None

try:  # pragma: no cover - GUI binding depends on runtime environment
    from PySide6.QtCore import QObject, Signal, Slot
except ImportError:  # pragma: no cover
    try:
        from PyQt6.QtCore import QObject, pyqtSignal as Signal, pyqtSlot as Slot
    except ImportError:  # pragma: no cover
        from PyQt5.QtCore import QObject, pyqtSignal as Signal, pyqtSlot as Slot

from models.scraped_data import ScrapedData
from services.discovery import DiscoveryScope, DiscoveryService


logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, int, int], None]
BatchCallback = Callable[[object], None]
PauseCallback = Callable[[], None]
LogCallback = Callable[[str], None]
StatusCallback = Callable[[dict], None]


@dataclass(frozen=True)
class SourceDefinition:
    name: str
    engine: str
    discovery_url: str
    link_selectors: tuple[str, ...]
    wait_for: str | None = None
    result_limit: int = 4


@dataclass(frozen=True)
class FetchOutcome:
    url: str
    html: str | None
    blocked: bool = False
    block_reason: str = ""
    screenshot_path: str = ""
    source_name: str = ""


class ScrapingService:
    SERVICE_VERSION = "2026-04-22-live-fallback"
    CACHE_TTL_SECONDS = 60 * 60 * 6
    MAX_RESULTS = 12
    DISCOVERY_MAX_URLS = 100
    DISCOVERY_MAX_EXTERNAL_DOMAINS = 40
    REQUEST_TIMEOUT_SECONDS = 12
    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    USER_AGENTS = (
        USER_AGENT,
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.6367.91 Safari/537.36",
    )
    BLOCKED_PAGE_KEYWORDS = (
        "security verification",
        "cloudflare",
        "captcha",
    )
    BLOCKED_HOST_KEYWORDS = (
        "zoominfo.com",
        "crunchbase.com",
        "apollo.io",
        "linkedin.com",
        "angel.co",
        "bing.com",
        "duckduckgo.com",
        "google.com",
        "youtube.com",
        "facebook.com",
        "instagram.com",
        "x.com",
        "twitter.com",
        "tiktok.com",
        "yelp.com",
    )
    CONTACT_TITLE_PATTERN = re.compile(
        r"(?P<name>[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\s*[,|\-–]\s*"
        r"(?P<title>Founder|Co-Founder|CEO|Owner|Director|Managing Director|President|Manager)",
    )
    REVERSE_CONTACT_TITLE_PATTERN = re.compile(
        r"(?P<title>Founder|Co-Founder|CEO|Owner|Director|Managing Director|President|Manager)"
        r"\s*[:\-]\s*(?P<name>[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})"
    )
    EMAIL_PATTERN = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.IGNORECASE)
    PHONE_PATTERN = re.compile(r"(?:\+?\d{1,3}[\s().-]*)?(?:\d[\s().-]*){7,}\d")
    SOURCE_DEFINITIONS = (
        SourceDefinition(
            name="DuckDuckGo HTML",
            engine="static",
            discovery_url="https://html.duckduckgo.com/html/?q={query}",
            link_selectors=(
                "a.result__a::attr(href)",
                ".result__title a::attr(href)",
            ),
            result_limit=6,
        ),
        SourceDefinition(
            name="Bing Search",
            engine="static",
            discovery_url="https://www.bing.com/search?q={query}",
            link_selectors=("li.b_algo h2 a::attr(href)",),
        ),
        SourceDefinition(
            name="DuckDuckGo Search",
            engine="dynamic",
            discovery_url="https://duckduckgo.com/?q={query}&ia=web",
            link_selectors=(
                "a[data-testid='result-title-a']::attr(href)",
                "h2 a::attr(href)",
                "a.result__a::attr(href)",
            ),
            wait_for="a[data-testid='result-title-a'], h2 a",
        ),
        SourceDefinition(
            name="Google Search",
            engine="dynamic",
            discovery_url="https://www.google.com/search?q={query}",
            link_selectors=(
                "div.g a::attr(href)",
                "div#search a::attr(href)",
                "a[href^='/url?q=']::attr(href)",
            ),
            wait_for="div#search",
        ),
    )

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        discovery_service: DiscoveryService | None = None,
    ):
        self.cache_dir = Path(cache_dir or ".cache/scrapes")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.debug_dir = self.cache_dir / "debug"
        self.debug_dir.mkdir(parents=True, exist_ok=True)
        self._html_cache: dict[str, str] = {}
        self.discovery_service = discovery_service or DiscoveryService()
        self._dynamic_fetch_disabled_reason = ""

    def scrape_scope(
        self,
        country: str,
        industry: str,
        progress_callback: ProgressCallback | None = None,
        batch_callback: BatchCallback | None = None,
    ) -> dict:
        logger.info(
            "ScrapingService %s starting scope scrape for country=%s industry=%s sources=%s",
            self.SERVICE_VERSION,
            country,
            industry,
            [source.name for source in self.SOURCE_DEFINITIONS],
        )
        scope_key = self._scope_key(country, industry)
        cached_records = self._load_cache(scope_key)
        if cached_records is not None:
            self._emit_progress(
                progress_callback,
                f"Loaded cached results for {industry} in {country}.",
                len(cached_records),
                len(cached_records),
            )
            if batch_callback and cached_records:
                batch_callback(cached_records)
            return {
                "records": cached_records,
                "from_cache": True,
                "status": "completed" if cached_records else "no results",
            }

        records: list[dict] = []
        seen_keys: set[str] = set()
        blocked_events: list[dict] = []
        discovery_result = self._discover_scope_candidates(
            country,
            industry,
            progress_callback=progress_callback,
        )
        candidate_links = discovery_result["candidate_urls"]
        blocked_events.extend(discovery_result.get("blocked_events", []))
        crawl_records = discovery_result.get("discovery", {}).get("crawl_records", [])
        total_candidates = max(len(candidate_links), 1)

        for candidate_index, candidate in enumerate(candidate_links, start=1):
            if len(records) >= self.MAX_RESULTS:
                break

            self._emit_progress(
                progress_callback,
                f"Extracting records from discovered site {candidate_index}/{total_candidates}...",
                candidate_index - 1,
                total_candidates,
            )
            record = self._extract_record_from_url(
                candidate,
                source_name="Discovery Service",
                country=country,
                industry=industry,
            )
            if not record:
                continue
            if record.get("status") == "blocked":
                blocked_events.append(record)
                continue

            dedupe_key = self._dedupe_key(record)
            if dedupe_key in seen_keys:
                continue

            seen_keys.add(dedupe_key)
            records.append(record)
            if batch_callback:
                batch_callback([record])

        final_status = self._resolve_final_status(records, blocked_events)
        if not records and crawl_records:
            preview_rows = self.build_discovery_preview_rows(
                crawl_records,
                country=country,
                industry=industry,
            )
            if preview_rows:
                records.extend(preview_rows)
                if batch_callback:
                    batch_callback(preview_rows)
                final_status = "completed"
        if final_status == "completed":
            self._save_cache(scope_key, records)

        self._emit_progress(
            progress_callback,
            f"Completed scrape for {industry} in {country}.",
            len(records),
            self.MAX_RESULTS,
        )
        return {
            "records": records,
            "from_cache": False,
            "status": final_status,
            "blocked_events": blocked_events,
        }

    def scrape_target_url(
        self,
        target_url: str,
        *,
        technique: str = "HTML Parsing (Static)",
        selector_type: str = "CSS Selector",
        field_mapping: str = "",
        progress_callback: ProgressCallback | None = None,
        pause_callback: PauseCallback | None = None,
    ) -> dict:
        analysis = self.analyze_target_page(
            target_url,
            technique=technique,
            selector_type=selector_type,
            field_mapping=field_mapping,
            progress_callback=progress_callback,
            pause_callback=pause_callback,
        )
        status = analysis.get("status", "completed")
        return {
            "target_url": analysis.get("target_url", ""),
            "status": status,
            "records": analysis.get("records", []),
            "mapped_fields": analysis.get("mapped_fields", {}),
            "html_length": analysis.get("html_length", 0),
            "page_title": analysis.get("page_title", ""),
        }

    def analyze_target_page(
        self,
        target_url: str,
        *,
        technique: str = "JS Rendering (Dynamic)",
        selector_type: str = "CSS Selector",
        field_mapping: str = "",
        progress_callback: ProgressCallback | None = None,
        pause_callback: PauseCallback | None = None,
    ) -> dict:
        normalized_url = self._normalize_target_url(target_url)
        if not normalized_url:
            raise ValueError("A valid target URL is required before running a scraper job.")

        self._emit_progress(progress_callback, "Preparing target URL...", 0, 4)
        self._pause_if_requested(pause_callback)
        outcome = self._fetch_target_page(normalized_url, technique=technique, source_name="Target URL Scrape")
        self._emit_progress(progress_callback, "Fetching page content...", 1, 4)
        self._pause_if_requested(pause_callback)

        if outcome.blocked:
            blocked_record = self._build_blocked_record(
                outcome,
                normalized_url,
                country="Configured Target",
                industry="Configured Target",
                source_name="Target URL Scrape",
            )
            return {
                "target_url": normalized_url,
                "status": "blocked",
                "records": [blocked_record],
                "mapped_fields": {},
                "html_length": len(outcome.html or ""),
                "page_title": "",
            }

        html = outcome.html or ""
        if not html:
            return {
                "target_url": normalized_url,
                "status": "no results",
                "records": [],
                "mapped_fields": {},
                "html_length": 0,
                "page_title": "",
            }

        selector = Selector(text=html)
        self._emit_progress(progress_callback, "Extracting page fields...", 2, 4)
        self._pause_if_requested(pause_callback)
        mapped_field_lists = self._extract_mapped_field_lists(selector, field_mapping, selector_type)
        records = self._extract_page_records(
            selector,
            normalized_url,
            field_mapping,
            selector_type,
        )
        self._emit_progress(progress_callback, "Packaging scrape output...", 3, 4)
        self._pause_if_requested(pause_callback)
        self._emit_progress(progress_callback, "Completed target scrape.", 4, 4)
        return {
            "target_url": normalized_url,
            "status": "completed" if records else "no results",
            "records": records,
            "mapped_fields": {key: values[:3] for key, values in mapped_field_lists.items()},
            "html_length": len(html),
            "page_title": selector.css("title::text").get(default="").strip(),
        }

    def test_selectors(
        self,
        target_url: str,
        *,
        technique: str,
        selector_type: str,
        field_mapping: str,
    ) -> dict:
        analysis = self.analyze_target_page(
            target_url,
            technique=technique,
            selector_type=selector_type,
            field_mapping=field_mapping,
        )
        selector = Selector(text=(self._fetch_target_page(
            analysis.get("target_url", target_url),
            technique=technique,
            source_name="Selector Tester",
        ).html or ""))
        mapped_field_lists = self._extract_mapped_field_lists(selector, field_mapping, selector_type)
        results = []
        for field_name, values in mapped_field_lists.items():
            results.append(
                {
                    "field": field_name,
                    "found": bool(values),
                    "sample": values[0] if values else "",
                    "count": len(values),
                }
            )
        return {
            "status": analysis.get("status", "completed"),
            "results": results,
            "page_title": analysis.get("page_title", ""),
        }

    def suggest_selectors(
        self,
        target_url: str,
        *,
        technique: str = "JS Rendering (Dynamic)",
        selector_type: str = "CSS Selector",
    ) -> dict:
        normalized_url = self._normalize_target_url(target_url)
        outcome = self._fetch_target_page(
            normalized_url,
            technique=technique,
            source_name="Selector Suggester",
        )
        if not outcome.html:
            return {"mapping": {}, "samples": {}, "status": "no results"}

        selector = Selector(text=outcome.html)
        candidates = self._selector_candidate_library(normalized_url)
        suggested_mapping: dict[str, str] = {}
        sample_values: dict[str, list[str]] = {}

        for field_name, expressions in candidates.items():
            for expression in expressions:
                values = self._extract_selector_values(
                    selector,
                    expression,
                    use_xpath=selector_type.casefold() == "xpath",
                )
                cleaned = [value for value in values if value][:3]
                if cleaned:
                    suggested_mapping[field_name] = expression
                    sample_values[field_name] = cleaned
                    break

        return {
            "mapping": suggested_mapping,
            "samples": sample_values,
            "status": "completed" if suggested_mapping else "no results",
        }

    def _get_job_urls(self, job: dict) -> list[str]:
        target_url = self._normalize_target_url(str(job.get("target_url", "")).strip())
        batch_urls = [
            self._normalize_target_url(str(url).strip())
            for url in job.get("batch_urls", []) or []
            if str(url).strip()
        ]
        base_urls = batch_urls or ([target_url] if target_url else [])
        if not base_urls:
            raise ValueError("Job has no target URL configured.")

        pagination_type = str(job.get("pagination_type", "None") or "None").strip()
        pagination_key = pagination_type.casefold()
        max_pages = max(1, int(job.get("max_pages", 1) or 1))
        pagination_url_pattern = str(job.get("pagination_url_pattern", "") or "").strip()

        if pagination_key == "url pattern":
            if not pagination_url_pattern:
                logger.warning(
                    "Job %s uses URL Pattern pagination but has no pagination_url_pattern configured. Falling back to the base URL only.",
                    job.get("name", "Unnamed Job"),
                )
                return base_urls

            urls: list[str] = []
            for base_url in base_urls:
                for page_number in range(1, max_pages + 1):
                    if "{n}" in pagination_url_pattern:
                        if pagination_url_pattern.startswith("http"):
                            candidate = pagination_url_pattern.replace("{n}", str(page_number))
                        else:
                            candidate = urljoin(
                                base_url,
                                pagination_url_pattern.replace("{n}", str(page_number)),
                            )
                    else:
                        separator = "&" if "?" in base_url else "?"
                        candidate = f"{base_url}{separator}page={page_number}"
                    normalized = self._normalize_target_url(candidate)
                    if normalized not in urls:
                        urls.append(normalized)
            return urls

        if pagination_key in {"none", "", "auto-detect", "infinite scroll"}:
            return base_urls

        return base_urls

    def scrape_job(
        self,
        job: dict,
        *,
        progress_callback: ProgressCallback | None = None,
        batch_callback: BatchCallback | None = None,
        log_callback: LogCallback | None = None,
        status_callback: StatusCallback | None = None,
        pause_callback: PauseCallback | None = None,
    ) -> dict:
        urls = self._get_job_urls(job)
        if not urls:
            raise ValueError("No target URLs are configured for this job.")

        total_records: list[dict] = []
        execution_log: list[str] = []
        zero_record_warnings: list[str] = []
        current_total_pages = max(len(urls), 1)
        processed_pages = 0
        total_url_count = len(urls)
        pagination_type = str(job.get("pagination_type", "None") or "None").strip()
        pagination_key = pagination_type.casefold()

        for url_index, url in enumerate(urls, start=1):
            if pagination_key == "auto-detect":
                page_urls = self._resolve_paginated_urls(
                    url,
                    pagination_type=pagination_type,
                    pagination_url_pattern=str(job.get("pagination_url_pattern", "")),
                    max_pages=int(job.get("max_pages", 10) or 10),
                    technique=str(job.get("scraping_technique", "JS Rendering (Dynamic)")),
                )
            else:
                page_urls = [url]

            if pagination_key == "auto-detect":
                current_total_pages = max(
                    sum(
                        len(
                            self._resolve_paginated_urls(
                                candidate,
                                pagination_type=pagination_type,
                                pagination_url_pattern=str(job.get("pagination_url_pattern", "")),
                                max_pages=int(job.get("max_pages", 10) or 10),
                                technique=str(job.get("scraping_technique", "JS Rendering (Dynamic)")),
                            )
                        )
                        for candidate in urls
                    ),
                    1,
                )
            else:
                current_total_pages = max(len(urls), 1)

            for page_number, page_url in enumerate(page_urls, start=1):
                processed_pages += 1
                log_line = f"Loaded page: {page_url}"
                execution_log.append(log_line)
                if log_callback:
                    log_callback(log_line)

                self._emit_progress(
                    progress_callback,
                    f"Rendering page {page_number} of {len(page_urls)}...",
                    processed_pages - 1,
                    current_total_pages,
                )
                self._pause_if_requested(pause_callback)

                outcome = self._fetch_target_page(
                    page_url,
                    technique=str(job.get("scraping_technique", "JS Rendering (Dynamic)")),
                    source_name=job.get("name", "Configured Job"),
                    pagination_type=str(job.get("pagination_type", "None")),
                )
                if outcome.blocked:
                    message = f"WARNING: Blocked while loading {page_url}."
                    execution_log.append(message)
                    if log_callback:
                        log_callback(message)
                    continue

                selector = Selector(text=outcome.html or "")
                records = self._extract_page_records(
                    selector,
                    page_url,
                    str(job.get("field_mapping", "")),
                    str(job.get("selector_type", "CSS Selector")),
                )
                total_records.extend(records)

                page_message = (
                    f"Page {page_number} complete — {len(records)} records extracted"
                )
                execution_log.append(page_message)
                if log_callback:
                    log_callback(page_message)

                if batch_callback and records:
                    batch_callback(records)

                current_url_total = len(total_records)
                estimated_minutes = max(
                    0,
                    round(
                        (max(current_total_pages - processed_pages, 0))
                        * float(job.get("page_delay_seconds", 2.0) or 2.0)
                        / 60,
                    ),
                )
                if status_callback:
                    status_callback(
                        {
                            "current_action": f"Rendering page {page_number} of {len(page_urls)}...",
                            "records_found_this_page": len(records),
                            "total_records": current_url_total,
                            "pages_completed": processed_pages,
                            "total_pages": current_total_pages,
                            "estimated_minutes_remaining": estimated_minutes,
                            "current_url": page_url,
                            "page_counter_text": f"Page {page_number} of {len(page_urls)} | {current_url_total} records collected so far",
                            "status_indicator": self._status_indicator_for_page(records, page_number, len(page_urls)),
                            "recent_records": self._build_recent_record_summaries(total_records[-3:]),
                            "url_index": url_index,
                            "total_urls": total_url_count,
                            "url_progress_text": f"URL {url_index}: {page_url}",
                        }
                    )

                self._emit_progress(
                    progress_callback,
                    f"Processed page {page_number} of {len(page_urls)}.",
                    processed_pages,
                    current_total_pages,
                )
                self._pause_if_requested(pause_callback)
                delay_seconds = float(job.get("page_delay_seconds", 2.0) or 2.0)
                if processed_pages < current_total_pages:
                    if status_callback:
                        status_callback(
                            {
                                "current_action": f"Waiting {delay_seconds:.1f}s before the next page...",
                                "status_indicator": "waiting",
                                "current_url": page_url,
                                "url_index": url_index,
                                "total_urls": total_url_count,
                                "url_progress_text": f"URL {url_index}: {page_url}",
                            }
                        )
                    self._controlled_sleep(delay_seconds, pause_callback=pause_callback)

            if not total_records:
                zero_record_warnings.append(
                    "WARNING: All selectors returned 0 matches. Field mapping may be incorrect."
                )

        final_status = "completed" if total_records else "no results"
        if not total_records:
            for line in zero_record_warnings:
                execution_log.append(line)
                if log_callback:
                    log_callback(line)

        return {
            "status": final_status,
            "records": total_records,
            "execution_log": execution_log,
            "error_summary": self._build_error_summary(total_records, execution_log),
        }

    def _discover_links(
        self,
        source: SourceDefinition,
        country: str,
        industry: str,
    ) -> tuple[list[str], list[dict]]:
        query = quote_plus(f"{industry} companies in {country}")
        url = source.discovery_url.format(query=query)

        outcome = (
            self._fetch_dynamic_html(url, wait_for=source.wait_for, source_name=source.name)
            if source.engine == "dynamic"
            else self._fetch_static_html(url, source_name=source.name)
        )
        if outcome.blocked and not outcome.screenshot_path and source.engine != "dynamic":
            dynamic_block = self._fetch_dynamic_html(
                url,
                wait_for=source.wait_for,
                source_name=source.name,
            )
            if dynamic_block.blocked and dynamic_block.screenshot_path:
                outcome = dynamic_block
        if outcome.blocked:
            return [], [self._build_blocked_event(outcome)]
        if not outcome.html:
            return [], []

        selector = Selector(text=outcome.html)
        candidates: list[str] = []
        for css_query in source.link_selectors:
            for href in selector.css(css_query).getall():
                normalized = self._normalize_result_link(href, url)
                if not normalized or not self._is_candidate_url(normalized):
                    continue
                if normalized not in candidates:
                    candidates.append(normalized)
                if len(candidates) >= source.result_limit:
                    return candidates, []
        return candidates, []

    def _discover_scope_candidates(
        self,
        country: str,
        industry: str,
        progress_callback: ProgressCallback | None = None,
    ) -> dict:
        bootstrap_links: list[str] = []
        blocked_events: list[dict] = []
        total_sources = len(self.SOURCE_DEFINITIONS)

        for source_index, source in enumerate(self.SOURCE_DEFINITIONS, start=1):
            self._emit_progress(
                progress_callback,
                f"Bootstrapping seed sites with {source.name}...",
                source_index - 1,
                total_sources,
            )
            source_links, source_blocked_events = self._discover_links(source, country, industry)
            bootstrap_links.extend(source_links)
            blocked_events.extend(source_blocked_events)
            self._emit_progress(
                progress_callback,
                f"Collected bootstrap seeds from {source.name}.",
                source_index,
                total_sources,
            )

        seed_domains = self._extract_seed_domains(bootstrap_links)
        self._emit_progress(
            progress_callback,
            "Running DiscoveryService crawl...",
            0,
            max(len(seed_domains), 1),
        )
        discovery_result = self.discovery_service.discover(
            DiscoveryScope(
                country=country,
                industry=industry,
                seed_domains=seed_domains,
                max_urls=self.DISCOVERY_MAX_URLS,
                max_external_domains=self.DISCOVERY_MAX_EXTERNAL_DOMAINS,
                crawl_recursively=True,
            )
        )

        discovered_urls = discovery_result.get("discovered_urls", [])
        candidate_urls = self._dedupe_urls(
            [
                url
                for url in bootstrap_links + discovered_urls
                if self._is_candidate_url(url)
            ]
        )
        self._emit_progress(
            progress_callback,
            f"Discovery found {len(candidate_urls)} candidate URLs.",
            len(candidate_urls),
            len(candidate_urls),
        )
        return {
            "seed_domains": seed_domains,
            "candidate_urls": candidate_urls,
            "discovery": discovery_result,
            "blocked_events": blocked_events,
        }

    def _extract_record_from_url(
        self,
        url: str,
        source_name: str,
        country: str,
        industry: str,
    ) -> dict | None:
        static_outcome = self._fetch_static_html(url, source_name=source_name)
        if static_outcome.blocked and not static_outcome.screenshot_path:
            dynamic_block = self._fetch_dynamic_html(url, source_name=source_name)
            if dynamic_block.blocked and dynamic_block.screenshot_path:
                static_outcome = dynamic_block
        if static_outcome.blocked:
            return self._build_blocked_record(static_outcome, url, country, industry, source_name)

        html = static_outcome.html
        if not html:
            dynamic_outcome = self._fetch_dynamic_html(url, source_name=source_name)
            if dynamic_outcome.blocked:
                return self._build_blocked_record(dynamic_outcome, url, country, industry, source_name)
            html = dynamic_outcome.html
        if not html:
            return None

        selector = Selector(text=html)
        visible_text = self._collect_visible_text(selector)
        company_name = self._extract_company_name(selector, url)
        description = self._extract_description(selector)
        linkedin_url = self._extract_linkedin_url(selector)
        emails = self.EMAIL_PATTERN.findall(html)
        phones = self.PHONE_PATTERN.findall(visible_text)
        contact_person, job_title = self._extract_contact_details(visible_text)

        if not any([company_name, linkedin_url, emails, phones, description]):
            return None

        try:
            record = ScrapedData(
                linkedin_url=linkedin_url or "",
                company_name=company_name or self._company_name_from_url(url),
                contact_person=contact_person or "Unknown Contact",
                job_title=job_title or "Not specified",
                description=description or "No description available.",
                email=emails[0] if emails else "",
                phone=phones[0] if phones else "",
                industry=industry,
                location=country,
                website_url=url,
                source=source_name,
            )
        except Exception:
            return None

        payload = record.model_dump()
        payload["phone_number"] = payload.get("phone", "")
        payload["status"] = "completed"
        return payload

    def _extract_seed_domains(self, urls: list[str]) -> list[str]:
        domains: list[str] = []
        for url in urls:
            hostname = urlparse(url).netloc.casefold().removeprefix("www.")
            if hostname and hostname not in domains:
                domains.append(hostname)
        return domains

    def _fetch_static_html(self, url: str, source_name: str = "") -> FetchOutcome:
        if url in self._html_cache:
            cached = self._html_cache[url]
            blocked, reason = self._detect_bot_protection(cached)
            return FetchOutcome(
                url=url,
                html=cached,
                blocked=blocked,
                block_reason=reason,
                source_name=source_name,
            )

        request = Request(
            url,
            headers={
                "User-Agent": self._choose_user_agent(),
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        try:
            with urlopen(request, timeout=self.REQUEST_TIMEOUT_SECONDS) as response:
                content = response.read().decode("utf-8", errors="ignore")
        except (HTTPError, URLError, TimeoutError, ValueError):
            return FetchOutcome(url=url, html=None, source_name=source_name)

        blocked, reason = self._detect_bot_protection(content)
        if blocked:
            logger.warning("Bot protection detected for %s via static fetch: %s", url, reason)
            return FetchOutcome(
                url=url,
                html=content,
                blocked=True,
                block_reason=reason,
                source_name=source_name,
            )

        self._html_cache[url] = content
        return FetchOutcome(url=url, html=content, source_name=source_name)

    def _fetch_dynamic_html(
        self,
        url: str,
        wait_for: str | None = None,
        source_name: str = "",
        networkidle_timeout_ms: int = 3000,
    ) -> FetchOutcome:
        if self._dynamic_fetch_disabled_reason:
            logger.info(
                "Skipping dynamic fetch for %s via %s because Playwright dynamic fetch is disabled: %s",
                url,
                source_name or "dynamic",
                self._dynamic_fetch_disabled_reason,
            )
            return FetchOutcome(url=url, html=None, source_name=source_name)

        if url in self._html_cache:
            cached = self._html_cache[url]
            blocked, reason = self._detect_bot_protection(cached)
            return FetchOutcome(
                url=url,
                html=cached,
                blocked=blocked,
                block_reason=reason,
                source_name=source_name,
            )

        try:
            return asyncio.run(
                self._fetch_dynamic_html_async(
                    url,
                    wait_for=wait_for,
                    source_name=source_name,
                    networkidle_timeout_ms=networkidle_timeout_ms,
                )
            )
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(
                    self._fetch_dynamic_html_async(
                        url,
                        wait_for=wait_for,
                        source_name=source_name,
                        networkidle_timeout_ms=networkidle_timeout_ms,
                    )
                )
            finally:
                loop.close()
        except NotImplementedError as exc:
            self._disable_dynamic_fetch(exc)
            return FetchOutcome(url=url, html=None, source_name=source_name)
        except (PlaywrightError, PlaywrightTimeoutError, PermissionError, OSError) as exc:
            logger.warning(
                "Dynamic fetch failed for %s via %s: %s",
                url,
                source_name or "dynamic",
                exc,
            )
            return FetchOutcome(url=url, html=None, source_name=source_name)

    def _fetch_infinite_scroll_html(
        self,
        url: str,
        source_name: str = "",
    ) -> FetchOutcome:
        if self._dynamic_fetch_disabled_reason:
            return self._fetch_dynamic_html(url, source_name=source_name)
        try:
            return asyncio.run(
                self._fetch_infinite_scroll_html_async(url, source_name=source_name)
            )
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                return loop.run_until_complete(
                    self._fetch_infinite_scroll_html_async(url, source_name=source_name)
                )
            finally:
                loop.close()

    async def _fetch_infinite_scroll_html_async(
        self,
        url: str,
        source_name: str = "",
    ) -> FetchOutcome:
        browser = None
        async with async_playwright() as playwright:
            try:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page(user_agent=self._choose_user_agent())
                if stealth_async is not None:
                    await stealth_async(page)
                await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=self.REQUEST_TIMEOUT_SECONDS * 1000,
                )
                previous_height = 0
                for _ in range(6):
                    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    await page.wait_for_timeout(1200)
                    current_height = await page.evaluate("document.body.scrollHeight")
                    if current_height == previous_height:
                        break
                    previous_height = current_height
                content = await page.content()
                blocked, reason = self._detect_bot_protection(content)
                return FetchOutcome(
                    url=url,
                    html=content,
                    blocked=blocked,
                    block_reason=reason,
                    source_name=source_name,
                )
            except Exception:
                return self._fetch_dynamic_html(url, source_name=source_name)
            finally:
                if browser is not None:
                    await browser.close()

    async def _fetch_dynamic_html_async(
        self,
        url: str,
        wait_for: str | None = None,
        source_name: str = "",
        networkidle_timeout_ms: int = 3000,
    ) -> FetchOutcome:
        browser = None
        async with async_playwright() as playwright:
            try:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page(user_agent=self._choose_user_agent())
                if stealth_async is not None:
                    await stealth_async(page)

                await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=self.REQUEST_TIMEOUT_SECONDS * 1000,
                )
                if wait_for:
                    try:
                        await page.wait_for_selector(
                            wait_for,
                            timeout=min(10000, self.REQUEST_TIMEOUT_SECONDS * 1000),
                        )
                    except (PlaywrightTimeoutError, PlaywrightError) as exc:
                        if "timeout" not in str(exc).casefold():
                            raise
                        logger.info(
                            "Proceeding without selector match for %s via %s; using current DOM snapshot. reason=%s",
                            url,
                            source_name or "dynamic",
                            exc,
                        )
                try:
                    await page.wait_for_load_state(
                        "networkidle",
                        timeout=max(3000, networkidle_timeout_ms),
                    )
                except (PlaywrightTimeoutError, PlaywrightError) as exc:
                    if "timeout" not in str(exc).casefold():
                        raise
                    logger.info(
                        "Proceeding without networkidle for %s via %s; using current DOM snapshot. reason=%s",
                        url,
                        source_name or "dynamic",
                        exc,
                    )
                await page.wait_for_timeout(1200)
                content = await page.content()
                blocked, reason = self._detect_bot_protection(content)
                screenshot_path = ""
                if blocked:
                    screenshot_path = await self._save_debug_screenshot(page, source_name or "dynamic")
                    logger.warning("Bot protection detected for %s via dynamic fetch: %s", url, reason)
            except NotImplementedError as exc:
                self._disable_dynamic_fetch(exc)
                return FetchOutcome(url=url, html=None, source_name=source_name)
            except (PlaywrightError, PlaywrightTimeoutError, PermissionError, OSError) as exc:
                logger.warning(
                    "Dynamic fetch failed for %s via %s: %s",
                    url,
                    source_name or "dynamic",
                    exc,
                )
                return FetchOutcome(url=url, html=None, source_name=source_name)
            finally:
                if browser is not None:
                    await browser.close()

        if content:
            self._html_cache[url] = content
        return FetchOutcome(
            url=url,
            html=content,
            blocked=blocked,
            block_reason=reason,
            screenshot_path=screenshot_path,
            source_name=source_name,
        )

    def _collect_visible_text(self, selector: Selector) -> str:
        chunks = [
            chunk.strip()
            for chunk in selector.css("body *::text").getall()
            if chunk and chunk.strip()
        ]
        return " ".join(chunks[:800])

    def _extract_company_name(self, selector: Selector, url: str) -> str:
        candidates = [
            selector.css("meta[property='og:site_name']::attr(content)").get(),
            selector.css("meta[property='og:title']::attr(content)").get(),
            selector.css("h1::text").get(),
            selector.css("title::text").get(),
        ]
        for candidate in candidates:
            if candidate and candidate.strip():
                return candidate.strip().split("|")[0].split(" - ")[0].strip()
        return self._company_name_from_url(url)

    def _extract_description(self, selector: Selector) -> str:
        candidates = [
            selector.css("meta[name='description']::attr(content)").get(),
            selector.css("meta[property='og:description']::attr(content)").get(),
            selector.css("p::text").get(),
        ]
        for candidate in candidates:
            if candidate and candidate.strip():
                return " ".join(candidate.split())[:280]
        return ""

    def _extract_linkedin_url(self, selector: Selector) -> str:
        links = selector.css("a::attr(href)").getall()
        for href in links:
            if "linkedin.com/company" in href or "linkedin.com/in/" in href:
                return href
        return ""

    def _extract_contact_details(self, text: str) -> tuple[str, str]:
        match = self.CONTACT_TITLE_PATTERN.search(text)
        if match:
            return match.group("name"), match.group("title")

        reverse_match = self.REVERSE_CONTACT_TITLE_PATTERN.search(text)
        if reverse_match:
            return reverse_match.group("name"), reverse_match.group("title")

        return "", ""

    def _extract_mapped_fields(
        self,
        selector: Selector,
        field_mapping: str,
        selector_type: str,
    ) -> dict[str, str]:
        extracted = self._extract_mapped_field_lists(selector, field_mapping, selector_type)
        return {
            field_name: values[0]
            for field_name, values in extracted.items()
            if values
        }

    def _extract_mapped_field_lists(
        self,
        selector: Selector,
        field_mapping: str,
        selector_type: str,
    ) -> dict[str, list[str]]:
        try:
            mapping = json.loads(field_mapping) if field_mapping else {}
        except json.JSONDecodeError:
            return {}

        if not isinstance(mapping, dict):
            return {}

        extracted: dict[str, list[str]] = {}
        use_xpath = selector_type.casefold() == "xpath"

        for field_name, expression in mapping.items():
            if not isinstance(expression, str) or not expression.strip():
                continue

            raw_values = self._extract_selector_values(
                selector,
                expression.strip(),
                use_xpath=use_xpath,
            )
            if raw_values:
                extracted[str(field_name).strip()] = raw_values

        return extracted

    def _extract_selector_value(
        self,
        selector: Selector,
        expression: str,
        *,
        use_xpath: bool,
    ) -> str:
        try:
            nodes = selector.xpath(expression) if use_xpath else selector.css(expression)
            value = nodes.get(default="").strip()
            if value and "<" not in value:
                return " ".join(value.split())

            text_value = nodes.xpath("string()").get(default="").strip()
            if text_value:
                return " ".join(text_value.split())
        except Exception:
            return ""
        return ""

    def _extract_selector_values(
        self,
        selector: Selector,
        expression: str,
        *,
        use_xpath: bool,
    ) -> list[str]:
        values: list[str] = []
        try:
            expressions = [part.strip() for part in expression.split(",") if part.strip()]
            for partial in expressions:
                nodes = selector.xpath(partial) if use_xpath else selector.css(partial)
                raw_values = nodes.getall()
                for raw_value in raw_values:
                    candidate = self._clean_selector_output(raw_value)
                    if candidate and candidate not in values:
                        values.append(candidate)
                if values:
                    return values
        except Exception:
            return []
        return values

    def _clean_selector_output(self, value: str) -> str:
        normalized = " ".join(str(value).replace("\xa0", " ").split()).strip()
        if not normalized:
            return ""
        if normalized.startswith("<") and normalized.endswith(">"):
            return ""
        return normalized

    def _extract_page_records(
        self,
        selector: Selector,
        page_url: str,
        field_mapping: str,
        selector_type: str,
    ) -> list[dict]:
        mapped_lists = self._extract_mapped_field_lists(selector, field_mapping, selector_type)
        if not mapped_lists:
            record = self._build_fallback_record(selector, page_url)
            return [record] if record else []

        record_count = max((len(values) for values in mapped_lists.values()), default=0)
        records: list[dict] = []
        for index in range(record_count):
            payload = {
                "linkedin_url": self._value_at(mapped_lists.get("linkedin_url", []), index),
                "company_name": self._value_at(mapped_lists.get("company", []), index) or self._company_name_from_url(page_url),
                "contact_person": self._value_at(mapped_lists.get("contact_person", []), index) or "Unknown Contact",
                "job_title": self._value_at(mapped_lists.get("job_title", []), index) or "Not specified",
                "description": self._value_at(mapped_lists.get("description", []), index) or "No description available.",
                "email": self._value_at(mapped_lists.get("email", []), index),
                "phone": self._value_at(mapped_lists.get("phone", []), index),
                "phone_number": self._value_at(mapped_lists.get("phone", []), index),
                "industry": self._value_at(mapped_lists.get("industry", []), index) or "Configured Target",
                "location": self._value_at(mapped_lists.get("location", []), index) or "Configured Target",
                "website_url": self._normalize_record_url(
                    self._value_at(mapped_lists.get("website_url", []), index),
                    page_url,
                )
                or page_url,
                "source": "Target URL Scrape",
                "rating": self._value_at(mapped_lists.get("rating", []), index),
                "status": "completed",
            }
            if self._record_has_signal(payload):
                records.append(payload)
        return records

    def _build_fallback_record(self, selector: Selector, page_url: str) -> dict | None:
        visible_text = self._collect_visible_text(selector)
        company_name = self._extract_company_name(selector, page_url)
        description = self._extract_description(selector)
        linkedin_url = self._extract_linkedin_url(selector)
        emails = self.EMAIL_PATTERN.findall(visible_text)
        phones = self.PHONE_PATTERN.findall(visible_text)
        contact_person, job_title = self._extract_contact_details(visible_text)
        if not any([company_name, description, emails, phones, linkedin_url]):
            return None
        return {
            "linkedin_url": linkedin_url or "",
            "company_name": company_name or self._company_name_from_url(page_url),
            "contact_person": contact_person or "Unknown Contact",
            "job_title": job_title or "Not specified",
            "description": description or "No description available.",
            "email": emails[0] if emails else "",
            "phone": phones[0] if phones else "",
            "phone_number": phones[0] if phones else "",
            "industry": "Configured Target",
            "location": "Configured Target",
            "website_url": page_url,
            "source": "Target URL Scrape",
            "status": "completed",
        }

    def _value_at(self, values: list[str], index: int) -> str:
        if index < len(values):
            return values[index]
        if len(values) == 1:
            return values[0]
        return ""

    def _record_has_signal(self, record: dict) -> bool:
        return any(
            str(record.get(key, "")).strip()
            for key in ("company_name", "email", "phone", "website_url", "description")
        )

    def _normalize_record_url(self, value: str, base_url: str) -> str:
        if not value:
            return ""
        return self._normalize_result_link(value, base_url) or value

    def _fetch_target_page(
        self,
        target_url: str,
        *,
        technique: str,
        source_name: str,
        pagination_type: str = "None",
    ) -> FetchOutcome:
        use_dynamic = "dynamic" in technique.casefold() or "js rendering" in technique.casefold()
        dynamic_networkidle_timeout_ms = 15000 if use_dynamic else 3000
        if pagination_type.casefold() == "infinite scroll":
            return self._fetch_infinite_scroll_html(target_url, source_name=source_name)

        fetch_method = self._fetch_dynamic_html if use_dynamic else self._fetch_static_html
        if use_dynamic:
            outcome = fetch_method(
                target_url,
                source_name=source_name,
                networkidle_timeout_ms=dynamic_networkidle_timeout_ms,
            )
        else:
            outcome = fetch_method(target_url, source_name=source_name)
        if (not outcome.html or outcome.blocked) and not use_dynamic:
            dynamic_outcome = self._fetch_dynamic_html(
                target_url,
                source_name=source_name,
                networkidle_timeout_ms=15000,
            )
            if dynamic_outcome.html or dynamic_outcome.blocked:
                return dynamic_outcome
        return outcome

    def _resolve_paginated_urls(
        self,
        target_url: str,
        *,
        pagination_type: str,
        pagination_url_pattern: str,
        max_pages: int,
        technique: str,
    ) -> list[str]:
        normalized = self._normalize_target_url(target_url)
        page_limit = max(1, min(max_pages, 500))
        type_key = pagination_type.casefold()
        if type_key in {"none", ""}:
            return [normalized]
        if type_key == "url pattern":
            return self._build_pattern_page_urls(normalized, pagination_url_pattern, page_limit)
        if type_key == "auto-detect":
            return self._discover_auto_paginated_urls(normalized, page_limit, technique)
        if type_key == "infinite scroll":
            return [normalized]
        return [normalized]

    def _build_pattern_page_urls(
        self,
        base_url: str,
        pagination_url_pattern: str,
        page_limit: int,
    ) -> list[str]:
        urls = []
        if "{n}" in pagination_url_pattern:
            pattern = pagination_url_pattern
            for page_number in range(1, page_limit + 1):
                if pagination_url_pattern.startswith("http"):
                    candidate = pattern.replace("{n}", str(page_number))
                else:
                    candidate = urljoin(base_url, pattern.replace("{n}", str(page_number)))
                urls.append(candidate)
            return urls

        separator = "&" if "?" in base_url else "?"
        return [f"{base_url}{separator}page={page_number}" for page_number in range(1, page_limit + 1)]

    def _discover_auto_paginated_urls(
        self,
        base_url: str,
        page_limit: int,
        technique: str,
    ) -> list[str]:
        discovered = [base_url]
        current_url = base_url
        for _ in range(page_limit - 1):
            outcome = self._fetch_target_page(
                current_url,
                technique=technique,
                source_name="Pagination Discovery",
            )
            if not outcome.html:
                break
            next_url = self._detect_next_page_url(Selector(text=outcome.html), current_url)
            if not next_url or next_url in discovered:
                break
            discovered.append(next_url)
            current_url = next_url
        return discovered

    def _detect_next_page_url(self, selector: Selector, base_url: str) -> str | None:
        candidate_hrefs = []
        candidate_hrefs.extend(selector.css("a[rel='next']::attr(href)").getall())
        candidate_hrefs.extend(selector.css("a[aria-label*='Next']::attr(href)").getall())
        candidate_hrefs.extend(
            selector.xpath(
                "//a[contains(translate(normalize-space(string(.)), 'NEXT', 'next'), 'next')]/@href"
            ).getall()
        )
        candidate_hrefs.extend(selector.css("a[href*='page=']::attr(href)").getall())

        for href in candidate_hrefs:
            normalized = self._normalize_result_link(href, base_url)
            if normalized and normalized != base_url:
                return normalized
        return None

    def _selector_candidate_library(self, target_url: str) -> dict[str, list[str]]:
        common = {
            "company": [
                "h1::text",
                "h2 a::text",
                "h3 a::text",
                "[class*='company'] a::text",
                "[class*='provider'] a::text",
                "[data-testid*='company']::text",
            ],
            "website_url": [
                "a[href*='http']::attr(href)",
                "a[href*='/profile/']::attr(href)",
            ],
            "email": [
                "a[href^='mailto:']::attr(href)",
                "[class*='email']::text",
            ],
            "phone": [
                "a[href^='tel:']::attr(href)",
                "[class*='phone']::text",
            ],
            "rating": [
                "[class*='rating']::text",
                "[aria-label*='rating']::attr(aria-label)",
            ],
            "location": [
                "[class*='location']::text",
                "[data-testid*='location']::text",
                "address::text",
            ],
            "description": [
                "p::text",
                "[class*='description']::text",
                "[class*='summary']::text",
            ],
        }
        if "clutch.co" in target_url.casefold():
            common["company"].insert(0, "h3[class*='provider'] a::text")
            common["location"].insert(0, "[class*='provider__highlights'] [class*='location']::text")
        return common

    def _status_indicator_for_page(self, records: list[dict], page_number: int, total_pages: int) -> str:
        if records:
            return "extracting"
        if page_number < total_pages:
            return "rendering"
        return "waiting"

    def _build_recent_record_summaries(self, records: list[dict]) -> list[str]:
        summaries = []
        for record in records:
            summaries.append(
                " | ".join(
                    filter(
                        None,
                        [
                            record.get("company_name", ""),
                            record.get("website_url", ""),
                            record.get("industry", ""),
                        ],
                    )
                )
            )
        return summaries

    def _build_error_summary(self, records: list[dict], execution_log: list[str]) -> str:
        if records:
            return ""
        return (
            "0 records extracted. Possible causes:\n"
            "• CSS selectors do not match page structure\n"
            "• Page requires authentication or login\n"
            "• Target site blocked the scraper IP\n"
            "• JavaScript did not fully render before scraping\n"
            "Recommended action: Use the Selector Tester tool to verify your field mapping."
        )

    def _controlled_sleep(
        self,
        seconds: float,
        *,
        pause_callback: PauseCallback | None = None,
    ) -> None:
        deadline = time.time() + max(seconds, 0)
        while time.time() < deadline:
            self._pause_if_requested(pause_callback)
            time.sleep(min(0.2, max(deadline - time.time(), 0)))

    def _normalize_target_url(self, target_url: str) -> str:
        normalized = target_url.strip()
        if not normalized:
            return ""
        if not re.match(r"^https?://", normalized, flags=re.IGNORECASE):
            normalized = f"https://{normalized}"
        return normalized

    def _pause_if_requested(self, pause_callback: PauseCallback | None) -> None:
        if pause_callback:
            pause_callback()

    def _normalize_result_link(self, href: str, base_url: str) -> str | None:
        if not href:
            return None

        if href.startswith("/url?q="):
            href = href.split("/url?q=", 1)[1].split("&", 1)[0]

        if "duckduckgo.com/l/?" in href:
            parsed_redirect = urlparse(href)
            uddg = parse_qs(parsed_redirect.query).get("uddg", [])
            if uddg:
                href = unquote(uddg[0])

        parsed = urlparse(href)
        if parsed.scheme in ("http", "https"):
            return href

        if href.startswith("/"):
            return urljoin(base_url, href)

        return None

    def _is_candidate_url(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return False
        hostname = parsed.netloc.lower()
        if any(keyword in hostname for keyword in self.BLOCKED_HOST_KEYWORDS):
            return False
        if hostname.endswith(".pdf"):
            return False
        return True

    def _company_name_from_url(self, url: str) -> str:
        hostname = urlparse(url).netloc.lower()
        hostname = hostname.removeprefix("www.")
        if not hostname:
            return "Unknown Company"
        parts = hostname.split(".")
        return parts[0].replace("-", " ").replace("_", " ").title()

    def _dedupe_key(self, record: dict) -> str:
        values = [
            record.get("linkedin_url", "").strip().lower(),
            record.get("email", "").strip().lower(),
            record.get("website_url", "").strip().lower(),
            record.get("company_name", "").strip().lower(),
        ]
        return "|".join(values)

    def _scope_key(self, country: str, industry: str) -> str:
        raw = f"{country.strip().casefold()}::{industry.strip().casefold()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _dedupe_urls(self, urls: list[str]) -> list[str]:
        seen: set[str] = set()
        deduped: list[str] = []
        for url in urls:
            normalized = url.strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            deduped.append(normalized)
        return deduped

    def _cache_file(self, scope_key: str) -> Path:
        return self.cache_dir / f"{scope_key}.json"

    def _load_cache(self, scope_key: str) -> list[dict] | None:
        cache_file = self._cache_file(scope_key)
        if not cache_file.exists():
            return None

        try:
            payload = json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

        timestamp = payload.get("timestamp", 0)
        if time.time() - timestamp > self.CACHE_TTL_SECONDS:
            return None
        return payload.get("records", [])

    def _save_cache(self, scope_key: str, records: list[dict]) -> None:
        cache_file = self._cache_file(scope_key)
        payload = {"timestamp": time.time(), "records": records}
        cache_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _emit_progress(
        self,
        callback: ProgressCallback | None,
        message: str,
        completed: int,
        total: int,
    ) -> None:
        if callback:
            callback(message, completed, total)

    def _choose_user_agent(self) -> str:
        return random.choice(self.USER_AGENTS)

    def _detect_bot_protection(self, html: str | None) -> tuple[bool, str]:
        if not html:
            return False, ""

        normalized = html.casefold()
        for keyword in self.BLOCKED_PAGE_KEYWORDS:
            if keyword in normalized:
                return True, keyword
        return False, ""

    def _build_blocked_event(self, outcome: FetchOutcome) -> dict:
        return {
            "url": outcome.url,
            "status": "blocked",
            "reason": outcome.block_reason or "bot_protection_detected",
            "source": outcome.source_name,
            "screenshot_path": outcome.screenshot_path,
        }

    def _build_blocked_record(
        self,
        outcome: FetchOutcome,
        url: str,
        country: str,
        industry: str,
        source_name: str,
    ) -> dict:
        return {
            "linkedin_url": "",
            "company_name": self._company_name_from_url(url),
            "contact_person": "Unknown Contact",
            "job_title": "Not specified",
            "description": "Blocked by bot protection.",
            "email": "",
            "phone": "",
            "phone_number": "",
            "industry": industry,
            "location": country,
            "website_url": url,
            "source": source_name,
            "status": "blocked",
            "block_reason": outcome.block_reason or "bot_protection_detected",
            "screenshot_path": outcome.screenshot_path,
        }

    def _resolve_final_status(self, records: list[dict], blocked_events: list[dict]) -> str:
        if records:
            return "completed"
        if blocked_events:
            return "blocked"
        return "no results"

    def _disable_dynamic_fetch(self, exc: Exception) -> None:
        self._dynamic_fetch_disabled_reason = str(exc) or exc.__class__.__name__
        logger.warning(
            "Disabling Playwright dynamic fetch for the rest of this run because the current Python/asyncio runtime does not support subprocess transport: %s",
            self._dynamic_fetch_disabled_reason,
        )

    def build_blocked_placeholder_rows(
        self,
        blocked_events: list[dict],
        country: str,
        industry: str,
    ) -> list[dict]:
        rows: list[dict] = []
        for index, blocked in enumerate(blocked_events, start=1):
            blocked_url = blocked.get("website_url", blocked.get("url", ""))
            source = blocked.get("source", "Discovery Service")
            reason = blocked.get("block_reason", blocked.get("reason", "bot protection"))
            rows.append(
                {
                    "linkedin_url": "",
                    "company_name": f"Blocked Source {index}",
                    "contact_person": "Unavailable",
                    "job_title": "Unavailable",
                    "description": f"{source} was blocked by {reason}.",
                    "email": "",
                    "phone": "",
                    "phone_number": "",
                    "industry": industry,
                    "location": country,
                    "website_url": blocked_url,
                    "source": source,
                    "status": "blocked",
                }
            )
        return rows

    def build_discovery_preview_rows(
        self,
        crawl_records: list[dict],
        *,
        country: str,
        industry: str,
    ) -> list[dict]:
        rows: list[dict] = []
        seen_urls: set[str] = set()
        for record in crawl_records:
            url = str(record.get("url", "")).strip()
            if not url or url in seen_urls or not self._is_candidate_url(url):
                continue
            seen_urls.add(url)
            title = str(record.get("title", "")).strip()
            company_name = title or self._company_name_from_url(url)
            rows.append(
                {
                    "linkedin_url": "",
                    "company_name": company_name,
                    "contact_person": "Unknown Contact",
                    "job_title": "Not specified",
                    "description": title or "Discovered during recursive crawl.",
                    "email": "",
                    "phone": "",
                    "phone_number": "",
                    "industry": industry,
                    "location": country,
                    "website_url": url,
                    "source": "Discovery Crawl",
                    "status": "completed",
                }
            )
            if len(rows) >= self.MAX_RESULTS:
                break
        return rows

    async def _save_debug_screenshot(self, page: Page, source_name: str) -> str:
        safe_source = re.sub(r"[^a-zA-Z0-9_-]+", "-", source_name).strip("-").lower() or "dynamic"
        filename = f"{safe_source}-{int(time.time() * 1000)}.png"
        target = self.debug_dir / filename
        try:
            await page.screenshot(path=str(target), full_page=True)
            return str(target)
        except PlaywrightError:
            return ""


class ScraperWorker(QObject):
    progress = Signal(str, int, int)
    batch_ready = Signal(object)
    records_batch = Signal(object)
    finished = Signal(object)
    error = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        country: str | ScrapingService,
        industry: str,
        scraping_service: ScrapingService | str | None = None,
    ):
        super().__init__()
        if isinstance(country, ScrapingService):
            service = country
            actual_country = industry
            actual_industry = scraping_service if isinstance(scraping_service, str) else ""
        else:
            service = scraping_service if isinstance(scraping_service, ScrapingService) else None
            actual_country = country
            actual_industry = industry

        self.country = actual_country
        self.industry = actual_industry
        self.scraping_service = service or ScrapingService()
        self.records_batch = self.batch_ready
        self.failed = self.error

    @Slot()
    def run(self) -> None:
        try:
            result = self.scraping_service.scrape_scope(
                self.country,
                self.industry,
                progress_callback=self.progress.emit,
                batch_callback=self._emit_batch,
            )
            self.finished.emit(result)
        except Exception as exc:  # pragma: no cover - runtime/UI integration path
            logger.exception(
                "ScraperWorker failed for industry=%s country=%s",
                self.industry,
                self.country,
            )
            self.error.emit(str(exc))
            self.failed.emit(str(exc))

    def _emit_batch(self, payload: object) -> None:
        self.batch_ready.emit(payload)
        self.records_batch.emit(payload)
