from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.db.session import SessionLocal
from app.db.models import Lead
from app.worker.celery_app import celery_app
from app.runtime import configure_playwright_asyncio_policy, configure_psycopg_asyncio_policy

logger = logging.getLogger(__name__)


def _mock_leads() -> list[dict]:
    """Sample leads for testing when real scrape fails (captcha, selector changes, etc.)."""
    return [
        {"title": "E-commerce Website Redesign", "description": "Need a modern ecommerce site with product catalog, cart, and Stripe integration. Budget flexible for the right agency.", "budget": "£5,000 - £10,000", "location": "London"},
        {"title": "Web App for SaaS Startup", "description": "Building a B2B SaaS dashboard. React frontend, Node backend. Must have experience with real-time features.", "budget": "$8,000+", "location": "Remote"},
        {"title": "Quick 1-page brochure site", "description": "Simple landing page for my small business. Cheap and fast.", "budget": "£200", "location": "Manchester"},
    ]


@celery_app.task(name="scrape_leads_task")
def scrape_leads_task() -> str:
    """
    Celery task entrypoint. Uses asyncio.run() to drive async scraper.
    On failure, seeds mock leads if SCRAPE_MOCK_ON_FAILURE=true (default for PoC).
    """
    from app.services.scraper.bark_scraper import scrape_bark_leads
    from app.settings import get_settings

    try:
        # Playwright may require subprocess support which is typically proactor-based.
        configure_playwright_asyncio_policy()
        leads = asyncio.run(scrape_bark_leads())
    except Exception as e:
        logger.warning("Scrape failed: %s", e)
        if get_settings().scrape_mock_on_failure:
            leads = _mock_leads()
            logger.info("Using %s mock leads for testing", len(leads))
        else:
            raise

    # Async DB uses psycopg async and requires selector policy.
    configure_psycopg_asyncio_policy()
    asyncio.run(_upsert_leads(leads))
    return f"stored {len(leads)} leads"


@celery_app.task(name="process_leads_task")
def process_leads_task() -> str:
    """
    Scores unprocessed leads and generates proposals for high quality ones.
    """
    from app.services.ai.lead_processor import process_all_unscored_leads

    configure_psycopg_asyncio_policy()
    processed = asyncio.run(process_all_unscored_leads())
    return f"processed {processed} leads"


async def _upsert_leads(leads: list[dict]) -> None:
    async with SessionLocal() as session:
        for item in leads:
            title = (item.get("title") or "").strip()
            description = (item.get("description") or "").strip()
            budget = (item.get("budget") or "").strip()
            location = (item.get("location") or "").strip()

            if not title:
                continue

            # Naive de-dup: same title+location+budget
            q = select(Lead).where(
                Lead.title == title,
                Lead.location == location,
                Lead.budget == budget,
            )
            existing = (await session.execute(q)).scalars().first()
            if existing:
                if description and existing.description != description:
                    existing.description = description
                continue

            session.add(
                Lead(
                    title=title,
                    description=description,
                    budget=budget,
                    location=location,
                )
            )

        await session.commit()

