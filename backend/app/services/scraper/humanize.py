from __future__ import annotations

import asyncio
import random
from typing import Union

from playwright.async_api import Frame, Page


def _jitter(base: float, spread: float) -> float:
    return max(0.0, base + random.uniform(-spread, spread))


async def random_delay(min_s: float = 0.25, max_s: float = 1.2) -> None:
    await asyncio.sleep(random.uniform(min_s, max_s))


async def human_type(page_or_frame: Union[Page, Frame], selector: str, text: str, *, click_first: bool = True) -> None:
    if click_first:
        await page_or_frame.click(selector, timeout=30_000)
    await page_or_frame.type(selector, text, delay=int(_jitter(85, 35)))


async def human_mouse_wiggle(page: Page, *, moves: int = 10) -> None:
    box = page.viewport_size or {"width": 1200, "height": 800}
    w, h = box["width"], box["height"]
    x = random.randint(10, max(11, w - 10))
    y = random.randint(10, max(11, h - 10))
    await page.mouse.move(x, y)
    for _ in range(moves):
        x = min(max(0, x + random.randint(-120, 120)), w)
        y = min(max(0, y + random.randint(-120, 120)), h)
        await page.mouse.move(x, y, steps=random.randint(5, 20))
        await asyncio.sleep(_jitter(0.08, 0.05))

