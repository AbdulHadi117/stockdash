"""First-start data bootstrap: seed symbols, ingest tickers that have no prices."""
import logging
import os
import threading

from sqlalchemy import func, select

from app.core.database import SessionLocal, engine
from app.models import Price, Symbol
from app.services.ingestion import ingest_all
from app.services.seed import seed_symbols

log = logging.getLogger("uvicorn.error")
LOCK_KEY = 727002


def bootstrap() -> None:
    with engine.connect() as lock_conn:
        got = lock_conn.execute(select(func.pg_try_advisory_lock(LOCK_KEY))).scalar()
        if not got:
            return
        try:
            with SessionLocal() as db:
                seed_symbols(db)
                db.commit()
                empty = db.scalars(
                    select(Symbol.ticker)
                    .outerjoin(Price, Price.symbol_id == Symbol.id)
                    .group_by(Symbol.id, Symbol.ticker)
                    .having(func.count(Price.symbol_id) == 0)
                ).all()
                if not empty:
                    log.info("Bootstrap: all symbols already have prices")
                    return
                log.info("Bootstrap: ingesting %d symbols", len(empty))
                for t in empty:
                    try:
                        log.info("Bootstrap: %s -> %s", t, ingest_all(db, t))
                    except Exception:
                        log.exception("Bootstrap: ingest failed for %s", t)
                        db.rollback()
        except Exception:
            log.exception("Bootstrap failed")
        finally:
            lock_conn.execute(select(func.pg_advisory_unlock(LOCK_KEY)))
            lock_conn.commit()


def start_bootstrap() -> None:
    if os.getenv("BOOTSTRAP_ENABLED", "1") != "1":
        return
    threading.Thread(target=bootstrap, name="bootstrap", daemon=True).start()