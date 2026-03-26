from app.worker.celery_app import celery_app  # noqa: F401

# Ensure tasks register when worker imports package
from app.worker import tasks as _tasks  # noqa: F401

