from __future__ import annotations

import base64
import itertools
from urllib.parse import urlsplit, urlunsplit

try:
    from playwright_stealth import Stealth
except ModuleNotFoundError:
    Stealth = None


async def init_stealth_page(page, request) -> None:
    """Apply stealth defaults and lightweight fingerprint spoofing."""

    if Stealth is not None:
        await Stealth().apply_stealth_async(page)
    await page.add_init_script(
        """
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        Object.defineProperty(navigator, 'platform', { get: () => 'Win32' });
        Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
        Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 8 });
        Object.defineProperty(navigator, 'deviceMemory', { get: () => 8 });

        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {
            if (parameter === 37445) return 'Intel Inc.';
            if (parameter === 37446) return 'Intel Iris OpenGL Engine';
            return getParameter.call(this, parameter);
        };

        const toDataURL = HTMLCanvasElement.prototype.toDataURL;
        HTMLCanvasElement.prototype.toDataURL = function(...args) {
            const context = this.getContext('2d');
            if (context) {
                context.save();
                context.globalAlpha = 0.995;
                context.restore();
            }
            return toDataURL.apply(this, args);
        };
        """
    )


class PlaywrightStealthMiddleware:
    """Attach stealth defaults to every Playwright-backed Scrapy request."""

    @classmethod
    def from_crawler(cls, crawler):
        return cls()

    def process_request(self, request, spider):
        if not request.meta.get("playwright"):
            return None

        proxy = request.meta.get("proxy")
        if proxy:
            request.meta.setdefault("playwright_context", self._context_name(proxy))
            request.meta.setdefault("playwright_context_kwargs", {})
            request.meta["playwright_context_kwargs"].setdefault(
                "proxy",
                self._proxy_config(proxy),
            )
        else:
            request.meta.setdefault("playwright_context", "default")

        request.meta.setdefault("playwright_include_page", False)
        request.meta.setdefault("playwright_page_init_callback", init_stealth_page)
        return None

    def _context_name(self, proxy: str) -> str:
        return f"proxy-{abs(hash(proxy))}"

    def _proxy_config(self, proxy: str) -> dict[str, str]:
        parsed = urlsplit(proxy)
        server = urlunsplit((parsed.scheme, parsed.hostname or "", parsed.path, "", ""))
        if parsed.port:
            server = f"{server}:{parsed.port}"

        config = {"server": server}
        if parsed.username:
            config["username"] = parsed.username
        if parsed.password:
            config["password"] = parsed.password
        return config


class GlobalProxyMiddleware:
    """Rotate outbound requests through a global residential proxy pool."""

    def __init__(
        self,
        proxy_pool: list[str] | None = None,
        sticky_sessions: bool = True,
    ):
        self.proxy_pool = proxy_pool or []
        self.sticky_sessions = sticky_sessions
        self._cycle = itertools.cycle(self.proxy_pool) if self.proxy_pool else None

    @classmethod
    def from_crawler(cls, crawler):
        settings = crawler.settings
        return cls(
            proxy_pool=list(settings.getlist("DISCOVERY_PROXY_POOL")),
            sticky_sessions=settings.getbool("DISCOVERY_PROXY_STICKY_SESSIONS", True),
        )

    def process_request(self, request, spider):
        if not self._cycle:
            return None

        proxy = request.meta.get("proxy") if self.sticky_sessions else None
        if not proxy:
            proxy = next(self._cycle)
            request.meta["proxy"] = proxy

        credentials = self._extract_credentials(proxy)
        if credentials:
            request.headers["Proxy-Authorization"] = credentials
        return None

    def _extract_credentials(self, proxy: str) -> bytes | None:
        if "@" not in proxy or "://" not in proxy:
            return None

        auth_part = proxy.split("://", 1)[1].split("@", 1)[0]
        if ":" not in auth_part:
            return None

        return b"Basic " + base64.b64encode(auth_part.encode("utf-8"))
