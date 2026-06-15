"""
Celery application.

Broker  (Redis db 1): the queue tasks are pushed onto / pulled from.
Backend (Redis db 2): where task results/states are stored so the API (or
                      `celery.AsyncResult`) can read status.

We route all tasks to a dedicated `reports` queue. The worker in docker-compose
runs with `-Q reports`, so report generation can be scaled independently of any
other future task type.
"""
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "fieldops",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],   # import task modules so they register on startup
)

celery_app.conf.update(
    task_track_started=True,          # expose a STARTED state, not just PENDING->SUCCESS
    task_routes={"app.workers.tasks.*": {"queue": "reports"}},
    task_acks_late=True,              # ack only after completion -> survive a worker crash mid-task
    worker_prefetch_multiplier=1,     # don't hoard tasks; fair dispatch for long jobs
    result_expires=3600,             # results live 1h in the backend then auto-clean
)
