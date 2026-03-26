from __future__ import annotations

import asyncio
import platform


def configure_asyncio_for_platform() -> None:
    """Default Windows asyncio policy used for async DB (psycopg)."""
    configure_psycopg_asyncio_policy()


def configure_psycopg_asyncio_policy() -> None:
    """
    psycopg async requires a selector-based loop on Windows.
    """
    if platform.system().lower().startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def configure_playwright_asyncio_policy() -> None:
    """
    Playwright on Windows often needs subprocess support, which is available
    with the proactor-based loop.
    """
    if not platform.system().lower().startswith("win"):
        return

    # On some environments this may not exist; guard defensively.
    proactor = getattr(asyncio, "WindowsProactorEventLoopPolicy", None)
    if proactor is None:
        return

    asyncio.set_event_loop_policy(proactor())

