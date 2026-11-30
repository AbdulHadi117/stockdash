# StockDash

Stock market dashboard: price analytics, ARIMA/XGBoost forecasting with honest walk-forward evaluation, and in-app price alerts. Python, Streamlit, FastAPI, PostgreSQL, Docker Compose.

## Architecture

```mermaid
flowchart LR
    U["Browser"] -->|"HTTP :8501"| FE["Streamlit frontend"]
    FE -->|"REST + JWT"| API["FastAPI backend"]
    subgraph BE["Backend container"]
        API --> SVC["Services: auth, ingestion, forecasting, alerts"]
        SCH["APScheduler daily job"] --> SVC
    end
    SVC --> DB[("PostgreSQL 16")]
    SVC -->|"daily OHLCV"| YF["yfinance"]
```

- Frontend calls the API server-side; no CORS.
- Layers: routers -> services -> models. Pure forecasting logic has no DB or web imports.
- Only the frontend (127.0.0.1:8501) and API (127.0.0.1:8000) are published. Postgres is internal.

## Features

- Market page, three tabs: 
  - Market Data (summary + historical table), 
![MarketOverview](docs/screenshots/Market%20Overview.png)
  - Price & Returns (line/candlestick, daily returns), 
![Price&Returns](docs/screenshots/Price%20Returns.png)
  - Volatility & Comparison (rolling volatility 10/20/30/60 days, normalized multi-index comparison); stale-data notices.
![Volatitlity](docs/screenshots/Volatility%20Page.png)

- Forecast Page: ARIMA (log-returns) or XGBoost, horizon 1-30 days, 95% interval, metrics vs naive baseline, saved history.
![Forecast](docs/screenshots/Forecast.png)
- Watchlist / Alerts Page: named watchlists, price-above/below alerts evaluated daily, triggered alerts shown in-app.
![Watchlists](docs/screenshots/Watchlists.png)
![Alerts](docs/screenshots/Alerts.png)
- Auth: register, login, logout, persistent session.
![Registeration](docs/screenshots/Registeration%20Card.png)
- UI: sidebar navigation (st.navigation) with logo, user card, logout, backend status and latest data date; triggered-alert count in the nav label; centered login/register card with password-rule hints; dark theme from .streamlit/config.toml.
- 15 symbols: AAPL, MSFT, GOOG, AMD, MU, SMCI, C, HPQ, ^GSPC, ^DJI, ^IXIC, ^GDAXI, ^FCHI, ^HSI, ^BSESN.

## Quick start

Prerequisites: Git and Docker (Compose v2). Nothing else is installed on the host.

1. `git clone <repo-url> && cd stockdash`
2. `cp .env.example .env`
3. Generate a secret: `docker run --rm python:3.12-slim python -c "import secrets; print(secrets.token_urlsafe(48))"`
4. Edit `.env`: set `JWT_SECRET` (at least 32 characters) and `POSTGRES_PASSWORD`.
5. `docker compose up --build`
6. Open http://localhost:8501 and register.

On first start the backend runs migrations, seeds symbols, and fetches 5 years of daily prices in the background. This can take a few minutes depending on network; the Market page shows a loading notice until data arrives. API docs: http://localhost:8000/docs

## Configuration

| Variable | Purpose |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database credentials (compose builds `DATABASE_URL`) |
| `JWT_SECRET` | Token signing key, at least 32 characters |
| `BACKEND_URL` | Frontend only; backend base URL, default http://backend:8000 (API_URL accepted as fallback) |
| `SCHEDULER_ENABLED` | Optional, default `1`; add under backend `environment` in `docker-compose.yml` |
| `BOOTSTRAP_ENABLED` | Optional, default `1`; same as above |

`.env` is git-ignored. Never commit it.

## Common commands

- Rebuild after dependency changes: `docker compose up --build`
- Manual seed/ingest: `docker compose exec backend python -m app.cli seed` and `... ingest [--ticker X]`
- New migration: `docker compose exec backend alembic revision --autogenerate -m "<msg>"`, review it, then `docker compose exec backend alembic upgrade head`
- Tests: `docker compose exec backend python -m pytest -q`
- Reset all data: `docker compose down -v`

## API overview

| Area | Routes | Auth |
|---|---|---|
| Health | `GET /health` | no |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`; `GET /auth/me` | mixed |
| Market | `GET /symbols`, `/symbols/{ticker}/prices`, `/market/summary` | no |
| Refresh | `POST /symbols/{ticker}/refresh` | yes |
| Forecasts | `POST /forecasts`, `GET /forecasts`, `GET /forecasts/{id}` | yes |
| Watchlists | `/watchlists`, `/watchlists/{id}/items` | yes |
| Alerts | `/alerts`, `/alerts/{id}`, `GET /alerts/events` | yes |

## Security design

- Passwords: bcrypt (cost 12), policy checks, uniform "Invalid credentials", 5 failed logins lock the account for 15 minutes. Password policy: 8+ characters (max 72 bytes), letters and digits; rejects common words, sequences (abcd, 1234), 3+ repeated characters, repeated blocks, and the email name.
- Tokens: 15-minute access JWT (HS256, pinned algorithm, required claims). Refresh tokens are opaque, stored hashed, rotated on every use; reuse revokes the whole token family.
- Every user-owned query filters by `user_id`; other users' resources return 404.
- Pydantic validation on all inputs, rate limiting (slowapi), security headers, no secrets in the repo, non-root containers, localhost-only ports.

## Forecasting method

- Target: log-return of adjusted close, last ~756 trading days.
- ARIMA: order (p,q <= 2) chosen by AIC, ADF and Ljung-Box reported. XGBoost: lag and rolling features, time-ordered training, recursive multi-step, residual-bootstrap interval.
- Evaluation: walk-forward over the last 250 days (refit every 60), 1-day-ahead, vs a naive baseline (zero return; previous day's sign for direction). MAE, RMSE, directional accuracy.
- Beating the baseline is not guaranteed and often does not happen on daily returns. Results are reported as they are.

## Known limitations

- Not financial advice.
- yfinance is an unofficial data source and can fail or rate-limit; stale-data notices appear after 4 days without new data.
- Daily data only: alerts are evaluated once per day (22:30 UTC, Mon-Fri) while the containers are running, with no catch-up for missed runs.
- XGBoost intervals exclude model uncertainty, so they are optimistic. Forecast dates skip weekends but not market holidays.
- Refresh token cookie is JS-readable (HttpOnly/Secure need a reverse proxy with HTTPS).
- Rate limits key on a shared client IP (the frontend container), so they are flood guards only.
- Duplicate-email 409 allows enumeration; no email verification, password reset, or MFA; expired refresh tokens are not purged.
- Runs locally with Docker Compose only; not deployed publicly. Streamlit Community Cloud hosts only the frontend, so it cannot run the backend, database or scheduler.
- Widget selections (symbol, date range) reset when switching pages.

## Troubleshooting

- Port in use: stop the process on 8000/8501 or change the published port in `docker-compose.yml`.
- No data after first start: `docker compose logs backend` (look for `Bootstrap` lines), then run the manual ingest command.
- Backend unhealthy: check `.env` values and that `JWT_SECRET` is at least 32 characters.
- Frontend shows "Service unavailable": backend is down or unhealthy; check docker compose logs backend.

## Project structure

```
stockdash/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── cli.py
│   │   ├── bootstrap.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── deps.py
│   │   │   ├── errors.py
│   │   │   ├── limiter.py
│   │   │   ├── password_policy.py
│   │   │   ├── scheduler.py
│   │   │   └── security.py
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── refresh_token.py
│   │   │   ├── symbol.py
│   │   │   ├── price.py
│   │   │   ├── watchlist.py
│   │   │   ├── alert.py
│   │   │   └── forecast.py
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── market.py
│   │   │   ├── forecasts.py
│   │   │   ├── watchlists.py
│   │   │   └── alerts.py
│   │   ├── schemas/
│   │   │   ├── auth.py
│   │   │   ├── market.py
│   │   │   ├── forecast.py
│   │   │   ├── watchlist.py
│   │   │   └── alert.py
│   │   └── services/
│   │       ├── auth_service.py
│   │       ├── ingestion.py
│   │       ├── seed.py
│   │       ├── forecasting.py
│   │       ├── forecast_service.py
│   │       └── alerts_service.py
│   └── tests/
│       ├── test_alerts.py
│       └── test_forecasting.py
└── frontend/
    ├── Dockerfile
    ├── requirements.txt
    ├── app.py
    ├── config.py
    ├── auth.py
    ├── auth_ui.py
    ├── shell.py
    ├── market_page.py
    ├── forecast_page.py
    ├── watchlist_page.py
    ├── .streamlit/
    │   └── config.toml
    └── assets/
        └── logo.svg
```