from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BLOCKED_HARD_MARKERS = (
    "captcha",
    "verify you are human",
    "access denied",
    "authentication required",
    "enable javascript and cookies",
    "human verification",
    "unusual traffic",
)

LOGIN_MARKERS = (
    "sign in",
    "log in",
    "login",
)

PASSWORD_MARKERS = (
    "password",
    "forgot password",
    "continue with google",
    "continue with email",
)


@dataclass(slots=True)
class AIExtractionResult:
    status: str
    company_name: str = ""
    employee_count: str = ""
    hq_location: str = ""
    key_contact_emails: list[str] | None = None
    raw_payload: dict[str, Any] | None = None


class AIExtractor:
    """
    LLM-backed extractor with a heuristic fallback.

    The network call is optional and only runs if `LLM_API_KEY` is configured.
    """

    EMAIL_PATTERN = re.compile(
        r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}",
        re.IGNORECASE,
    )
    EMPLOYEE_PATTERNS = (
        re.compile(r"(\d[\d,]*)\s*\+?\s*(?:employees|team members|staff)\b", re.I),
        re.compile(r"(?:employees|team size|headcount)\s*[:\-]?\s*(\d[\d,]*)", re.I),
    )
    LOCATION_PATTERNS = (
        re.compile(r"(?:headquartered in|headquarters in|hq in)\s+([A-Z][^.;,\n]{2,80})", re.I),
        re.compile(r"(?:location|headquarters)\s*[:\-]\s*([A-Z][^.;,\n]{2,80})", re.I),
    )

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: int = 25,
    ):
        self.api_key = api_key or os.getenv("LLM_API_KEY", "").strip()
        self.api_base_url = (
            api_base_url
            or os.getenv("LLM_API_BASE_URL", "https://api.openai.com/v1/chat/completions").strip()
        )
        self.model = model or os.getenv("LLM_MODEL", "gpt-4.1-mini").strip()
        self.timeout_seconds = timeout_seconds

    def extract(self, *, text: str, page_url: str = "") -> AIExtractionResult:
        normalized = text.strip()
        if self._looks_blocked(normalized):
            return AIExtractionResult(status="BLOCKED")

        if self.api_key:
            llm_result = self._extract_via_llm(normalized, page_url=page_url)
            if llm_result is not None:
                return llm_result

        return self._extract_heuristically(normalized)

    def _extract_via_llm(self, text: str, *, page_url: str) -> AIExtractionResult | None:
        prompt = (
            "From the provided text, extract the Company Name, Employee Count, HQ Location, "
            "and Key Contact Emails. Format the output as a clean JSON object with keys "
            "status, company_name, employee_count, hq_location, key_contact_emails. "
            "If the page is a CAPTCHA or Login screen, return status as BLOCKED."
        )
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You extract structured business information."},
                {
                    "role": "user",
                    "content": f"{prompt}\n\nURL: {page_url}\n\nTEXT:\n{text[:12000]}",
                },
            ],
        }
        request = Request(
            self.api_base_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
            return None

        content = self._extract_message_content(response_payload)
        if not content:
            return None
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return None
        return self._normalize_payload(parsed)

    def _extract_heuristically(self, text: str) -> AIExtractionResult:
        emails = self.EMAIL_PATTERN.findall(text)
        company_name = self._first_nonempty(
            self._company_from_text(text),
            "",
        )
        employee_count = self._first_match(self.EMPLOYEE_PATTERNS, text)
        hq_location = self._first_match(self.LOCATION_PATTERNS, text)
        status = "OK" if any([company_name, employee_count, hq_location, emails]) else "EMPTY"
        return AIExtractionResult(
            status=status,
            company_name=company_name,
            employee_count=employee_count,
            hq_location=hq_location,
            key_contact_emails=list(dict.fromkeys(emails[:5])),
        )

    def _normalize_payload(self, payload: dict[str, Any]) -> AIExtractionResult:
        status = str(payload.get("status", "OK")).upper()
        emails = payload.get("key_contact_emails") or []
        if isinstance(emails, str):
            emails = [emails]
        normalized = AIExtractionResult(
            status=status,
            company_name=str(payload.get("company_name", "")).strip(),
            employee_count=str(payload.get("employee_count", "")).strip(),
            hq_location=str(payload.get("hq_location", "")).strip(),
            key_contact_emails=[str(item).strip() for item in emails if str(item).strip()],
            raw_payload=payload,
        )
        if self._looks_blocked(" ".join([normalized.company_name, normalized.hq_location])):
            normalized.status = "BLOCKED"
        return normalized

    def _extract_message_content(self, payload: dict[str, Any]) -> str:
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            message = choices[0].get("message", {})
            content = message.get("content", "")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                text_parts = [
                    item.get("text", "")
                    for item in content
                    if isinstance(item, dict)
                ]
                return "".join(text_parts)
        return ""

    def _looks_blocked(self, text: str) -> bool:
        lowered = text.casefold()
        preview = lowered[:2000]
        if any(marker in preview for marker in BLOCKED_HARD_MARKERS):
            return True
        has_login = any(marker in preview for marker in LOGIN_MARKERS)
        has_password = any(marker in preview for marker in PASSWORD_MARKERS)
        return has_login and has_password

    def _first_match(self, patterns: tuple[re.Pattern[str], ...], text: str) -> str:
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return ""

    def _company_from_text(self, text: str) -> str:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for line in lines[:15]:
            if 2 <= len(line.split()) <= 8 and not self._looks_blocked(line):
                return line[:120]
        sentences = [segment.strip() for segment in re.split(r"[|:\n\-]{1,2}", text) if segment.strip()]
        for sentence in sentences[:10]:
            if 2 <= len(sentence.split()) <= 8 and not self._looks_blocked(sentence):
                return sentence[:120]
        return ""

    def _first_nonempty(self, *values: str) -> str:
        for value in values:
            if value and value.strip():
                return value.strip()
        return ""
