from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass

from playwright.async_api import Browser, Page, async_playwright

from app.settings import get_settings
from app.services.scraper.humanize import human_mouse_wiggle, human_type, random_delay

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BarkSelectors:
    # Login selectors — Bark uses FusionAuth (loginId = email/username)
    email_input: str = "input[name='loginId'], input[name='username'], input[type='email'], input[name='email']"
    password_input: str = "input[name='password'], input[type='password']"
    submit_button: str = "button[type='submit'], input[type='submit'], button:has-text('Login'), button:has-text('Sign in')"

    # Lead list selectors (best-effort; should be tuned)
    lead_card: str = "[data-testid*='request'], article, .request, .buyer-request"
    lead_title: str = "h1, h2, h3"
    lead_description: str = "p, .description, [data-testid*='description']"
    lead_budget: str = "text=/\\£|\\$|budget/i"
    lead_location: str = "text=/location|near|area|postcode|zip/i"


async def scrape_bark_leads() -> list[dict]:
    """
    Logs in and scrapes lead cards from Bark buyer requests area.

    Returns list of dicts:
    [{"title":..., "description":..., "budget":..., "location":...}, ...]
    """
    settings = get_settings()
    selectors = BarkSelectors()

    if not settings.bark_email or not settings.bark_password:
        raise RuntimeError("Missing BARK_EMAIL / BARK_PASSWORD in backend/.env")

    async with async_playwright() as p:
        browser = await _launch_browser(p)
        try:
            page = await _new_page(browser)
            await _login(page, selectors)
            await _navigate_to_requests(page)
            leads = await _extract_leads(page, selectors, max_leads=settings.scrape_max_leads)
            logger.info("Scraped %s leads", len(leads))
            return leads
        finally:
            await browser.close()


async def _launch_browser(p) -> Browser:
    settings = get_settings()
    browser = await p.chromium.launch(
        headless=settings.scrape_headless,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ],
    )
    return browser


async def _new_page(browser: Browser) -> Page:
    settings = get_settings()
    context = await browser.new_context(
        viewport={"width": random.choice([1280, 1366, 1440]), "height": random.choice([720, 768, 900])},
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        ),
        locale="en-GB",
    )
    page = await context.new_page()
    page.set_default_timeout(settings.scrape_timeout_ms)
    return page


async def _login(page: Page, selectors: BarkSelectors) -> None:
    settings = get_settings()
    login_url = f"{settings.bark_base_url.rstrip('/')}/login/"
    logger.info("Navigating to login: %s", login_url)
    await page.goto(login_url, wait_until="networkidle", timeout=settings.scrape_timeout_ms)
    await human_mouse_wiggle(page, moves=8)
    await random_delay(1.0, 2.0)

    # FusionAuth may render the form in the main page or an iframe
    target = page
    frames = page.frames
    if len(frames) > 1:
        for frame in frames:
            try:
                await frame.wait_for_selector("input[name='loginId'], input[name='username'], input[type='email']", timeout=5000, state="visible")
                target = frame
                logger.info("Found login form in iframe")
                break
            except Exception:
                continue

    email_sel = None
    for sel in ("input[name='loginId']", "input[name='username']", "input[type='email']", "input[name='email']"):
        try:
            await target.wait_for_selector(sel, timeout=10_000, state="visible")
            email_sel = sel
            logger.info("Found login field: %s", sel)
            break
        except Exception:
            continue
    if not email_sel:
        await target.wait_for_selector(selectors.email_input, timeout=settings.scrape_timeout_ms)
        email_sel = selectors.email_input

    await human_type(target, email_sel, settings.bark_email)
    await random_delay(0.4, 1.0)
    await human_type(target, selectors.password_input, settings.bark_password)
    await random_delay(0.4, 1.2)

    # Try clicking submit; some flows might require Enter.
    try:
        await target.click(selectors.submit_button)
    except Exception:
        await page.keyboard.press("Enter")

    await random_delay(1.0, 2.5)

    # Wait for navigation after login. Bark may show 2FA/verification; detect and fail fast.
    await page.wait_for_load_state("networkidle", timeout=settings.scrape_timeout_ms)
    if "login" in (page.url or "").lower():
        # Attempt one more time, then fail with clear message.
        logger.warning("Still on login page after submit; possible captcha/2FA.")
        raise RuntimeError("Login may require captcha/2FA or selectors need updating.")


async def _navigate_to_requests(page: Page) -> None:
    settings = get_settings()
    target = settings.bark_after_login_url
    logger.info("Navigating to buyer requests: %s", target)
    await random_delay(0.4, 1.0)
    await page.goto(target, wait_until="domcontentloaded")
    await page.wait_for_load_state("networkidle", timeout=settings.scrape_timeout_ms)
    await human_mouse_wiggle(page, moves=10)


async def _extract_leads(page: Page, selectors: BarkSelectors, *, max_leads: int) -> list[dict]:
    """
    Best-effort extractor:
    - Finds "cards" on the listing page
    - Pulls text from common sub-elements
    """
    await page.wait_for_timeout(800)

    # Dynamic loading: scroll a bit while collecting.
    results: list[dict] = []
    seen_keys: set[str] = set()

    for _ in range(8):
        await _collect_visible(page, selectors, results, seen_keys, max_leads=max_leads)
        if len(results) >= max_leads:
            break

        await human_mouse_wiggle(page, moves=4)
        await _scroll(page)
        await asyncio.sleep(random.uniform(0.6, 1.4))

    return results[:max_leads]


async def _collect_visible(
    page: Page,
    selectors: BarkSelectors,
    out: list[dict],
    seen_keys: set[str],
    *,
    max_leads: int,
) -> None:
    cards = await page.query_selector_all(selectors.lead_card)
    for card in cards:
        if len(out) >= max_leads:
            return

        title = (await _inner_text_first(card, selectors.lead_title)) or ""
        desc = (await _inner_text_first(card, selectors.lead_description)) or ""

        # Budget/location are notoriously inconsistent; attempt heuristics by searching nearby text.
        raw_text = (await card.inner_text()) or ""
        budget = _extract_budget(raw_text)
        location = _extract_location(raw_text)

        key = f"{title.strip()}|{location.strip()}|{budget.strip()}"
        if not title.strip() or key in seen_keys:
            continue
        seen_keys.add(key)

        out.append(
            {
                "title": title.strip(),
                "description": desc.strip(),
                "budget": budget.strip(),
                "location": location.strip(),
            }
        )


async def _inner_text_first(root, selector: str) -> str | None:
    try:
        el = await root.query_selector(selector)
        if not el:
            return None
        txt = await el.inner_text()
        return txt
    except Exception:
        return None


async def _scroll(page: Page) -> None:
    # Smooth-ish scroll
    delta = random.randint(600, 1200)
    await page.mouse.wheel(0, delta)


def _extract_budget(text: str) -> str:
    # Heuristic: find first line containing currency or "budget"
    for line in (l.strip() for l in text.splitlines()):
        if not line:
            continue
        if any(sym in line for sym in ("£", "$", "€")) or "budget" in line.lower():
            return line
    return ""


def _extract_location(text: str) -> str:
    # Heuristic: lines containing "near", "location", common UK tokens
    for line in (l.strip() for l in text.splitlines()):
        if not line:
            continue
        low = line.lower()
        if any(k in low for k in ("near", "location", "postcode", "zip", "area")):
            return line
        # weak hint: short city-ish strings sometimes appear as "London" etc
        if 2 <= len(line.split()) <= 4 and any(ch.isalpha() for ch in line) and any(ch.isdigit() for ch in line) is False:
            # don't overfit; only accept if it looks like a place and not a generic label
            if not any(k in low for k in ("budget", "urgent", "view", "request", "responses")):
                return line
    return ""

