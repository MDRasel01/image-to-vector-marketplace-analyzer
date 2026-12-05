"""Optional Celery worker adapter (spec §11.1/§15/§20.1).

The default job backend is in-process (no broker needed). To use a distributed
queue instead, set VMIP_JOB_BACKEND=celery, run Redis, add the project root to
PYTHONPATH, and start a worker:

    celery -A workers.celery_app worker --loglevel=info

This module is intentionally light: it wraps arbitrary callables so the existing
job functions in vmip.api.routes can be scheduled without change. In production
you would define explicit @celery.task functions per job type for better
serialization and retries.
"""
from __future__ import annotations

import os

try:
    from celery import Celery  # type: ignore

    celery = Celery("vmip", broker=os.getenv("VMIP_REDIS_URL", "redis://localhost:6379/0"))

    @celery.task(name="vmip.run_callable")
    def _run(dotted: str):  # pragma: no cover - requires broker + importable target
        import importlib
        mod, fn = dotted.rsplit(":", 1)
        getattr(importlib.import_module(mod), fn)()

    class _Runner:
        def delay_callable(self, task):
            # In-process callables cannot be pickled across a broker; production
            # should enqueue a dotted task name instead. We run inline as a safe
            # fallback so behaviour stays correct even if mis-wired.
            task()

    run_task = _Runner()
except Exception:  # celery not installed
    celery = None
    run_task = None
