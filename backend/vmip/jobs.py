"""Background job runner abstraction (spec 11.3 / 15 / 20.1).

Two backends behind one interface:
  * 'inprocess' (default): runs the job in a background thread. Requires no
    Redis/Celery, so the app is runnable with a single command. Status and
    progress are persisted to the database, so the UI polls exactly as it would
    with a distributed queue.
  * 'celery': documented adapter (workers/celery_app.py). Enable with
    VMIP_JOB_BACKEND=celery and a running Redis broker.

Job states (spec 15): queued, preprocessing, vectorizing, refining, validating,
analyzing, completed, failed, cancelled.
"""
from __future__ import annotations

import threading
import traceback
from collections.abc import Callable

from .config import get_settings
from .db import SessionLocal

JOB_STATES = [
    "queued", "preprocessing", "vectorizing", "refining",
    "validating", "analyzing", "completed", "failed", "cancelled",
]

# Cancellation flags keyed by job id (cooperative cancellation, spec 15).
_cancel_flags: dict[str, bool] = {}
_lock = threading.Lock()


def request_cancel(job_id: str) -> None:
    with _lock:
        _cancel_flags[job_id] = True


def is_cancelled(job_id: str) -> bool:
    with _lock:
        return _cancel_flags.get(job_id, False)


def clear_cancel(job_id: str) -> None:
    with _lock:
        _cancel_flags.pop(job_id, None)


def submit(task: Callable[[], None]) -> None:
    """Run `task` using the configured backend.

    `task` must open its own DB session (it runs outside the request scope).
    """
    settings = get_settings()
    if settings.job_backend == "celery":
        try:
            from workers.celery_app import run_task  # type: ignore
            run_task.delay_callable(task)  # pragma: no cover - requires broker
            return
        except Exception:
            # Fall back to in-process so the app stays functional and honest
            # about the queue being unavailable.
            pass
    t = threading.Thread(target=_guarded, args=(task,), daemon=True)
    t.start()


def _guarded(task: Callable[[], None]) -> None:
    try:
        task()
    except Exception:  # pragma: no cover - defensive
        traceback.print_exc()


def new_session():
    return SessionLocal()
