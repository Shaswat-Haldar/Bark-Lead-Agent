from __future__ import annotations

import platform

from celery import Celery

from app.runtime import configure_asyncio_for_platform
from app.settings import get_settings

configure_asyncio_for_platform()
settings = get_settings()

celery_app = Celery(
    "bark_agent",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.autodiscover_tasks(["app.worker"])

conf: dict = dict(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

# Windows + prefork is unstable for many setups; use solo pool for PoC reliability.
if platform.system().lower().startswith("win"):
    conf.update(
        worker_pool="solo",
        worker_concurrency=1,
    )

celery_app.conf.update(**conf)

