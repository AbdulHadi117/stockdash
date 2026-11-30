import extra_streamlit_components as stx
import streamlit as st

import auth
from auth_ui import render_auth_card
from config import APP_NAME
from forecast_page import render_forecast
from market_page import render_market
from shell import alert_count, current_email, render_sidebar
from watchlist_page import render_watchlist
from pathlib import Path

st.set_page_config(page_title=APP_NAME, page_icon="📈", layout="wide")
LOGO = Path(__file__).parent / "assets" / "logo.svg"


def _blank() -> None:
    pass

cm = stx.CookieManager(key="cookie_manager")
auth.try_restore(cm)

gate = st.empty()
if not st.session_state.get("access_token"):
    with gate.container():
        render_auth_card()
    if st.session_state.get("access_token"):
        gate.empty()

auth.flush_cookie(cm)

if not st.session_state.get("access_token"):
    st.navigation([st.Page(_blank, title=APP_NAME)], position="hidden")
    st.stop()

email = current_email()
n_alerts = alert_count()
if not st.session_state.get("access_token"):
    st.rerun()

auth.flush_cookie(cm)  # persists a refresh token rotated by api() above

watch_title = f"Watchlist / Alerts ({n_alerts})" if n_alerts else "Watchlist / Alerts"
st.logo(str(LOGO), size="large")
pg = st.navigation([
    st.Page(render_market, title="Market", icon=":material/candlestick_chart:",
            url_path="market", default=True),
    st.Page(render_forecast, title="Forecast", icon=":material/query_stats:",
            url_path="forecast"),
    st.Page(render_watchlist, title=watch_title, icon=":material/notifications:",
            url_path="watchlist"),
])
render_sidebar(email)
pg.run()