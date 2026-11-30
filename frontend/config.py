import os

BACKEND_URL = os.getenv("BACKEND_URL") or os.getenv("API_URL") or "http://backend:8000"
TIMEOUT = 10
APP_NAME = "StockDash"
TAGLINE = "Track. Forecast. Stay ahead."