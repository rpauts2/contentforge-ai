"""Browser-automation publishers for sites without a public write API.

Each publisher drives a real Chromium session via Playwright. Login is
expected to have been performed **once** manually by the operator; the
resulting storage state (cookies + localStorage) is persisted to disk
under ``BROWSER_STATE_DIR``. Subsequent publishes reuse that state —
they never see a login form.

This keeps us out of the business of storing raw passwords and of
juggling 2FA/captcha automation.

Playwright is an **optional** dependency (pyproject `[browser]`
extra). If it's not installed, ``get_browser_publisher()`` returns a
dry-run fallback, so the main backend boots fine without browser deps.

Current publishers:

- ``boosty``      — posts an article to a Boosty blog as a free public post.
- ``kwork``       — creates a digital-goods listing (``Цифровые товары`` section).
- ``advego_store`` — lists a ready-made article in the Advego article store.

Each publisher has a well-defined selector contract at the top of its
``_run()`` method. When a target site reshuffles its DOM (these sites
change fairly often), the selectors are the one place to edit.
"""

from __future__ import annotations

from abc import ABC
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

from app.core.config import settings
from app.modules.publisher import Publisher, PublishResult

if TYPE_CHECKING:  # pragma: no cover — type hints only
    from playwright.sync_api import BrowserContext, Page


# -------------------------------------------------------------------- #
# Shared Playwright helpers                                            #
# -------------------------------------------------------------------- #


def _playwright_available() -> bool:
    try:
        import playwright  # noqa: F401
    except ImportError:
        return False
    return True


def _state_dir(*, create: bool = False) -> Path:
    """Return the browser-state directory.

    When ``create=True`` is passed (e.g. during an active publish) we
    mkdir -p the directory. Callers that only *read* — like
    ``available_browser_publishers()`` used by the /publishers health
    endpoint — pass ``create=False`` so we never touch the filesystem
    from a readonly context (CI doesn't have ``/home/ubuntu``).
    """

    base = Path(settings.browser_state_dir).expanduser()
    if create:
        base.mkdir(parents=True, exist_ok=True)
    return base


def _state_path(platform: str, *, create_dir: bool = False) -> Path:
    return _state_dir(create=create_dir) / f"{platform}.json"


@contextmanager
def _browser_page(platform: str):  # type: ignore[no-untyped-def]
    """Open a Chromium context with the platform's persisted storage state.

    Yields a tuple (context, page). Closes everything on exit.
    """

    from playwright.sync_api import sync_playwright

    sp_path = _state_path(platform, create_dir=True)
    storage_kwargs: dict[str, Any] = {}
    if sp_path.exists():
        storage_kwargs["storage_state"] = str(sp_path)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=settings.browser_headless)
        try:
            ctx: BrowserContext = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
                ),
                locale="ru-RU",
                **storage_kwargs,
            )
            page: Page = ctx.new_page()
            page.set_default_timeout(int(settings.browser_timeout_ms))
            try:
                yield ctx, page
            finally:
                if settings.browser_persist_state:
                    ctx.storage_state(path=str(sp_path))
                ctx.close()
        finally:
            browser.close()


# -------------------------------------------------------------------- #
# Base class                                                            #
# -------------------------------------------------------------------- #


class BrowserPublisher(Publisher, ABC):
    """Common plumbing for Playwright-based publishers.

    Subclasses only implement ``_publish_article_via_browser()`` /
    ``_publish_product_via_browser()``. The base class handles:

    - A no-playwright fallback (returns ``success=False`` cleanly).
    - Wrapping the browser session in ``_browser_page()``.
    - Translating Playwright exceptions into ``PublishResult(success=False)``.
    """

    def __init__(self) -> None:
        if not _playwright_available():
            logger.info("{} publisher: playwright not installed → dry_run", self.platform)

    def _safe_run(self, fn, *, subject: str) -> PublishResult:  # type: ignore[no-untyped-def]
        if not _playwright_available():
            return PublishResult(
                success=False,
                platform=self.platform,
                error="playwright not installed; install extras: pip install -e '.[browser]'",
            )
        state = _state_path(self.platform)
        if not state.exists():
            return PublishResult(
                success=False,
                platform=self.platform,
                error=(
                    f"no saved browser session for '{self.platform}'. Run "
                    f"`python -m app.scripts.browser_login {self.platform}` once "
                    f"to log in, then retry."
                ),
            )
        try:
            with _browser_page(self.platform) as (_ctx, page):
                return fn(page)
        except Exception as exc:  # noqa: BLE001
            logger.warning("{} publisher {} failed: {}", self.platform, subject, exc)
            return PublishResult(success=False, platform=self.platform, error=str(exc)[:400])


# -------------------------------------------------------------------- #
# BoostyPublisher                                                       #
# -------------------------------------------------------------------- #


class BoostyPublisher(BrowserPublisher):
    """Creates a free public post on the configured Boosty blog."""

    platform = "boosty"

    def _run_article(self, page: Page, title: str, content: str) -> PublishResult:
        blog = settings.boosty_blog_name.strip()
        if not blog:
            return PublishResult(
                success=False,
                platform=self.platform,
                error="BOOSTY_BLOG_NAME not set",
            )
        page.goto(f"https://boosty.to/{blog}/new-post")
        # Selector contract. If Boosty rebrands, edit these three locators.
        page.wait_for_selector("[data-testid='post-title-input']")
        page.fill("[data-testid='post-title-input']", title[:200])
        page.fill("[data-testid='post-content-editor']", content[:18000])
        page.click("[data-testid='publish-button']")
        page.wait_for_url("**/posts/**", timeout=int(settings.browser_timeout_ms))
        post_url = page.url
        external_id = post_url.rsplit("/", 1)[-1]
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id=external_id,
            url=post_url,
            needs_manual_review=False,
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return self._safe_run(
            lambda page: self._run_article(page, title, content), subject="article"
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


# -------------------------------------------------------------------- #
# KworkPublisher                                                        #
# -------------------------------------------------------------------- #


class KworkPublisher(BrowserPublisher):
    """Creates a 'digital goods' listing on kwork.ru.

    The target is the "Цифровые товары" section (tangible deliverables
    attached as files, not service bookings).
    """

    platform = "kwork"

    def _run_product(
        self, page: Page, title: str, description: str, price_usd: float
    ) -> PublishResult:
        page.goto("https://kwork.ru/create-digital-good")
        page.wait_for_selector("input[name='title']")
        page.fill("input[name='title']", title[:70])
        page.fill("textarea[name='description']", description[:5000])
        # Kwork prices in RUB; rough conversion from USD with configurable rate.
        rub_price = max(500, int(price_usd * float(settings.usd_to_rub_rate or 100)))
        page.fill("input[name='price']", str(rub_price))
        page.click("button[type='submit']")
        page.wait_for_selector(".kwork-created-message, .notice-success", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,  # Kwork manually reviews each listing
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        price = float(meta.get("price_usd", 0) or 0)
        return self._safe_run(
            lambda page: self._run_product(page, title, description, price),
            subject="product",
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="kwork has no article endpoint; use publish_product",
        )


# -------------------------------------------------------------------- #
# AdvegoStorePublisher                                                  #
# -------------------------------------------------------------------- #


class AdvegoStorePublisher(BrowserPublisher):
    """Lists a ready-made article in the Advego article store.

    IMPORTANT: Advego runs AI-content detectors on every submission. Pair
    this publisher with a generated-content quality score >=80 (see
    app.modules.content_quality) and ideally an external AI-detection
    pre-check (planned PR #17 — originality.ai/gptzero). Otherwise
    expect the account to get banned within a handful of submissions.
    """

    platform = "advego_store"

    def _run_article(
        self, page: Page, title: str, content: str, price_usd: float
    ) -> PublishResult:
        page.goto("https://advego.com/shop/adv_add.php")
        page.wait_for_selector("input[name='name']")
        page.fill("input[name='name']", title[:100])
        page.fill("textarea[name='text']", content[:30000])
        rub_price = max(50, int(price_usd * float(settings.usd_to_rub_rate or 100)))
        page.fill("input[name='price']", str(rub_price))
        page.click("input[type='submit']")
        page.wait_for_selector(".shop-article-added, .success", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        price = float(meta.get("price_usd", 5) or 5)
        return self._safe_run(
            lambda page: self._run_article(page, title, content, price),
            subject="article",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


# -------------------------------------------------------------------- #
# EtxtStorePublisher / TextBrokerPublisher / IWriterPublisher           #
# -------------------------------------------------------------------- #


class EtxtStorePublisher(BrowserPublisher):
    """Posts a ready-made article to Etxt.ru's 'Магазин статей'.

    Selector contract — update _run_article if Etxt restyles the form.
    """

    platform = "etxt_store"

    def _run_article(
        self, page: Page, title: str, content: str, price_usd: float
    ) -> PublishResult:
        page.goto("https://www.etxt.ru/mywork/shop/add/")
        page.wait_for_selector("input[name='name']")
        page.fill("input[name='name']", title[:100])
        # Etxt wraps the WYSIWYG in iframe#text_ifr; here we just paste raw text
        # into the underlying textarea (works when the iframe is not yet booted).
        page.fill("textarea[name='text']", content[:30000])
        rub_price = max(50, int(price_usd * float(settings.usd_to_rub_rate or 100)))
        page.fill("input[name='price']", str(rub_price))
        page.click("button[type='submit'], input[type='submit']")
        page.wait_for_selector(".success, .shop-article-added, .b-notice_success", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        price = float(meta.get("price_usd", 3) or 3)
        return self._safe_run(
            lambda page: self._run_article(page, title, content, price),
            subject="article",
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


class TextBrokerPublisher(BrowserPublisher):
    """Textbroker.com 'OpenOrder' / 'DirectOrder' marketplace for ready-made
    articles (when you have author privileges) — or self-publish as a sample.

    Textbroker *heavily* polices AI content. Gate with ai_detection before
    every publish.
    """

    platform = "textbroker"

    def _run_article(
        self, page: Page, title: str, content: str
    ) -> PublishResult:
        page.goto("https://www.textbroker.com/author/my-articles/self-publish")
        page.wait_for_selector("input[name='title'], input#title")
        page.fill("input[name='title'], input#title", title[:120])
        page.fill("textarea[name='content'], textarea#content", content[:20000])
        page.click("button[type='submit'], input[type='submit']")
        page.wait_for_selector(".tb-success, .success, .confirmation", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return self._safe_run(
            lambda page: self._run_article(page, title, content), subject="article"
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


class IWriterPublisher(BrowserPublisher):
    """iwriter.com ready-made article submission."""

    platform = "iwriter"

    def _run_article(
        self, page: Page, title: str, content: str
    ) -> PublishResult:
        page.goto("https://www.iwriter.com/writer/article/new")
        page.wait_for_selector("input[name='title']")
        page.fill("input[name='title']", title[:120])
        page.fill("textarea[name='content'], textarea#content", content[:20000])
        page.click("button[type='submit'], input[type='submit']")
        page.wait_for_selector(".success, .confirmation, .alert-success", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return self._safe_run(
            lambda page: self._run_article(page, title, content), subject="article"
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        return self.publish_article(title=title, content=description, meta=meta)


# -------------------------------------------------------------------- #
# FlRuPublisher — freelance готовые работы                              #
# -------------------------------------------------------------------- #


class FlRuPublisher(BrowserPublisher):
    """Fl.ru 'Готовые работы' — уже сделанные шаблоны / PDF / цифровые товары.

    Fl.ru требует авторизованный профиль с подтверждённым email.
    """

    platform = "flru"

    def _run_product(
        self, page: Page, title: str, description: str, price_usd: float
    ) -> PublishResult:
        page.goto("https://www.fl.ru/readymade/add/")
        page.wait_for_selector("input[name='title']")
        page.fill("input[name='title']", title[:100])
        page.fill("textarea[name='descr']", description[:5000])
        rub_price = max(200, int(price_usd * float(settings.usd_to_rub_rate or 100)))
        page.fill("input[name='cost']", str(rub_price))
        page.click("button[type='submit'], input[type='submit']")
        page.wait_for_selector(".success, .msg-success, .readymade-success", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        price = float(meta.get("price_usd", 10) or 10)
        return self._safe_run(
            lambda page: self._run_product(page, title, description, price),
            subject="product",
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="fl.ru 'готовые работы' is a product marketplace; use publish_product",
        )


# -------------------------------------------------------------------- #
# CreativeMarketPublisher                                               #
# -------------------------------------------------------------------- #


class CreativeMarketPublisher(BrowserPublisher):
    """Creative Market digital goods upload. Each listing goes through ~1wk
    manual review by their team, so this is realistically a slow drip.
    """

    platform = "creativemarket"

    def _run_product(
        self, page: Page, title: str, description: str, price_usd: float
    ) -> PublishResult:
        page.goto("https://creativemarket.com/shop/products/new")
        page.wait_for_selector("input[name='title'], input#product-title")
        page.fill("input[name='title'], input#product-title", title[:90])
        page.fill("textarea[name='description']", description[:5000])
        page.fill("input[name='price'], input#product-price", f"{max(1, int(price_usd))}")
        page.click("button[type='submit'], button.cm-submit")
        page.wait_for_selector(".success, .cm-success, .submitted-for-review", timeout=30000)
        return PublishResult(
            success=True,
            platform=self.platform,
            external_id="",
            url=page.url,
            needs_manual_review=True,  # CM always reviews manually
        )

    def publish_product(
        self, *, title: str, description: str, files: list[str], meta: dict
    ) -> PublishResult:
        price = float(meta.get("price_usd", 15) or 15)
        return self._safe_run(
            lambda page: self._run_product(page, title, description, price),
            subject="product",
        )

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=False,
            platform=self.platform,
            error="creativemarket is a product marketplace; use publish_product",
        )


# -------------------------------------------------------------------- #
# Factory extension                                                     #
# -------------------------------------------------------------------- #


_BROWSER_CLASSES: dict[str, type[BrowserPublisher]] = {
    "boosty": BoostyPublisher,
    "kwork": KworkPublisher,
    "advego_store": AdvegoStorePublisher,
    "etxt_store": EtxtStorePublisher,
    "textbroker": TextBrokerPublisher,
    "iwriter": IWriterPublisher,
    "flru": FlRuPublisher,
    "creativemarket": CreativeMarketPublisher,
}


def get_browser_publisher(platform: str) -> Publisher | None:
    """Return a BrowserPublisher for *platform* or ``None`` if not ours.

    The main ``get_publisher()`` in ``publisher.py`` delegates to this
    for any platform in ``_BROWSER_CLASSES``.
    """

    cls = _BROWSER_CLASSES.get(platform)
    if cls is None:
        return None
    return cls()


def available_browser_publishers() -> dict[str, bool]:
    """Map platform → whether a saved browser session exists for it.

    Used by the UI to grey out platforms that haven't been logged in yet.
    """

    return {platform: _state_path(platform).exists() for platform in _BROWSER_CLASSES}
