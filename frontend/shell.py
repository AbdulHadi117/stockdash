import html
import time

import requests
import streamlit as st

import auth
from config import BACKEND_URL, TIMEOUT


@st.cache_data(ttl=30, show_spinner=False)
def backend_status() -> tuple[bool, str | None]:
    """Public data only, so sharing this cache across sessions is safe."""
    try:
        ok = requests.get(f"{BACKEND_URL}/health", timeout=TIMEOUT).ok
    except requests.RequestException:
        return False, None
    last = None
    if ok:
        try:
            r = requests.get(f"{BACKEND_URL}/market/summary", timeout=TIMEOUT)
            if r.ok:
                dates = [row["as_of"] for row in r.json() if row.get("as_of")]
                last = str(max(dates))[:10] if dates else None
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            pass
    return ok, last


def current_email() -> str:
    if "me_email" not in st.session_state:
        me = auth.api("GET", "/auth/me")
        if me.status_code == 200:
            st.session_state["me_email"] = me.json()["email"]
        elif not st.session_state.get("access_token"):
            st.rerun()
        else:
            return ""
    return st.session_state["me_email"]


def alert_count() -> int:
    """Per-user: kept in session_state, never st.cache_data."""
    now = time.time()
    if now - st.session_state.get("alerts_ts", 0) > 30:
        r = auth.api("GET", "/alerts")
        if r.status_code == 200:
            st.session_state["alerts_n"] = sum(
                1 for a in r.json() if a.get("status") == "triggered"
            )
        st.session_state["alerts_ts"] = now
    return st.session_state.get("alerts_n", 0)

NAV_CSS = """
<style>
[data-testid="stSidebarNavLink"] { padding: 0.6rem 0.75rem; }
[data-testid="stSidebarNavLink"] span { font-size: 1.15rem; font-weight: 500; }
</style>
"""

def _user_card(email: str) -> None:
    safe = html.escape(email)
    initial = html.escape(email[:1].upper() or "?")
    st.markdown(
        '<div style="display:flex;align-items:center;gap:.6rem">'
        '<div style="flex:none;width:2.2rem;height:2.2rem;border-radius:50%;'
        "box-sizing:border-box;background:#553D36;border:2px solid #857885;color:#FFFFFF;display:flex;align-items:center;"
        f'justify-content:center;font-weight:600">{initial}</div>'
        f'<div title="{safe}" style="min-width:0;overflow:hidden;'
        f'text-overflow:ellipsis;white-space:nowrap">{safe}</div></div>',
        unsafe_allow_html=True,
    )


def render_sidebar(email: str) -> None:
    with st.sidebar:
        st.html(NAV_CSS)
        _user_card(email or "Unknown user")
        st.divider()
        st.markdown(
            ""
        )
        st.button("Log out", icon=":material/logout:", on_click=auth.logout, width="stretch")
        st.divider()
        ok, last = backend_status()
        st.markdown("🟢 **Backend online**" if ok else "🔴 **Backend offline**")
        if last:
            st.caption(f"Latest data: {last}")