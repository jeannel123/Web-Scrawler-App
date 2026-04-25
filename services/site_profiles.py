from __future__ import annotations

from copy import deepcopy


SITE_PROFILES = {
    "Custom": {
        "name": "Custom",
        "url_patterns": [],
        "scraping_technique": "JS Rendering (Dynamic)",
        "selector_type": "CSS Selector",
        "rate_limit_rps": 2.0,
        "retry_attempts": 3,
        "retry_delay_minutes": 5,
        "pagination_type": "Auto-detect",
        "pagination_url_pattern": "",
        "max_pages": 10,
        "page_delay_seconds": 2.0,
        "field_mapping": {},
        "known_captcha_points": [],
        "outdated": False,
    },
    "Clutch.co": {
        "name": "Clutch.co",
        "url_patterns": ["clutch.co"],
        "scraping_technique": "JS Rendering (Dynamic)",
        "selector_type": "CSS Selector",
        "rate_limit_rps": 1.5,
        "retry_attempts": 5,
        "retry_delay_minutes": 10,
        "pagination_type": "URL Pattern",
        "pagination_url_pattern": "?page={n}",
        "max_pages": 20,
        "page_delay_seconds": 2.0,
        "field_mapping": {
            "company": "h3[class*='provider'] a::text, .provider__title a::text, [data-testid*='company'] a::text",
            "website_url": "a[href*='/profile/']::attr(href), a[href*='http']::attr(href)",
            "location": "[class*='location']::text, [data-testid*='location']::text",
            "rating": "[class*='rating']::text, [aria-label*='rating']::attr(aria-label)",
            "description": "p[class*='description']::text, [class*='summary']::text",
        },
        "known_captcha_points": [
            "High request volume across pages",
            "Repeated dynamic renders in short bursts",
        ],
        "outdated": False,
    },
}


def list_site_profiles() -> list[str]:
    return list(SITE_PROFILES)


def get_site_profile(name: str) -> dict:
    return deepcopy(SITE_PROFILES.get(name, SITE_PROFILES["Custom"]))


def detect_site_profile(url: str) -> str:
    normalized = (url or "").casefold()
    for profile_name, profile in SITE_PROFILES.items():
        if any(pattern in normalized for pattern in profile.get("url_patterns", [])):
            return profile_name
    return "Custom"
