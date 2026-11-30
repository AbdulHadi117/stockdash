from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.core.scheduler import start_scheduler, stop_scheduler
from app.routers import alerts, auth, forecasts, market, watchlists
from app.bootstrap import start_bootstrap
from app.core.errors import register_error_handlers

@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    start_bootstrap()
    yield
    stop_scheduler()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
register_error_handlers(app)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/auth"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(auth.router)
app.include_router(market.router)
app.include_router(market.market_router)
app.include_router(forecasts.router)
app.include_router(watchlists.router)
app.include_router(alerts.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "up"}
