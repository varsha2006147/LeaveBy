"""Celery: the background worker that sends reminders.

Three processes work together (see docker-compose.yml):
- Redis:  the message broker, a queue that holds tasks waiting to run.
- Beat:   a clock. Every minute it puts a "tick" task on the queue.
- Worker: takes tasks off the queue and runs them.

Why not just a loop inside the API? The API can run as several copies behind a load
balancer; each would send its own reminders and users would get duplicates. One Beat
schedules each tick once; workers can scale independently of the web server.

Run locally (with Redis running):
    celery -A app.worker worker --loglevel=info
    celery -A app.worker beat --loglevel=info
"""
from celery import Celery

from app.config import settings
from app.db import SessionLocal
from app.providers.registry import get_providers
from app.services.push import webpush_sender
from app.services.reminders import run_tick

celery = Celery("leaveby", broker=settings.redis_url)
celery.conf.update(
    timezone="Asia/Kolkata",
    beat_schedule={"reminders-tick": {"task": "app.worker.tick", "schedule": 60.0}},
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


@celery.task(name="app.worker.tick", ignore_result=True, expires=55)
def tick() -> dict:
    """Runs once a minute. `expires`: if a tick waited in the queue for a minute, skip it,
    the next one is already coming."""
    with SessionLocal() as db:
        return run_tick(db, get_providers(), webpush_sender)
