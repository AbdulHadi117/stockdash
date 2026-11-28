import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import func, select

from app.core.database import SessionLocal, engine
from app.services.alerts_service import evaluate_alerts
from app.services.ingestion import ingest_all

log = logging.getLogger("uvicorn.error")
LOCK_KEY = 727001
_scheduler: BackgroundScheduler | None = None


def daily_job() -> None:
    with engine.connect() as lock_conn:
        got = lock_conn.execute(select(func.pg_try_advisory_lock(LOCK_KEY))).scalar()
        if not got:
            log.info("Daily job already running elsewhere; skipping")
            return
        try:
            with SessionLocal() as db:
                try:
                    results = ingest_all(db, None)
                    log.info("Daily ingest: %s", results)
                except Exception:
                    log.exception("Daily ingest failed")
                    db.rollback()
                fired = evaluate_alerts(db)
                log.info("Daily alert evaluation: %d fired", fired)
        except Exception:
            log.exception("Daily job failed")
        finally:
            lock_conn.execute(select(func.pg_advisory_unlock(LOCK_KEY)))
            lock_conn.commit()


def start_scheduler() -> None:
    global _scheduler
    if os.getenv("SCHEDULER_ENABLED", "1") != "1" or _scheduler is not None:
        return
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        daily_job,
        CronTrigger(day_of_week="mon-fri", hour=22, minute=30, timezone="UTC"),
        id="daily_ingest_and_alerts",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )
    _scheduler.start()
    log.info("Scheduler started")


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None