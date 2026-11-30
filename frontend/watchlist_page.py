from urllib.parse import quote

import pandas as pd
import streamlit as st

from auth import api
from forecast_page import _err
from market_page import fetch_summary, fetch_symbols, is_stale

def _v() -> int:
    return st.session_state.get("wl_v", 0)


def _bump() -> None:
    st.session_state["wl_v"] = _v() + 1


def _watchlists():
    resp = api("GET", "/watchlists")
    if resp.status_code != 200:
        _err(resp)
        return
    lists = resp.json()

    with st.expander("New watchlist", expanded=not lists):
        name = st.text_input("Name", max_chars=50, key="wl_new_name")
        if st.button("Create", key="wl_create"):
            r = api("POST", "/watchlists", json={"name": name})
            if r.status_code == 201:
                _bump()
                st.rerun()
            else:
                _err(r)

    if not lists:
        st.caption("No watchlists yet.")
        return

    v = _v()
    by_id = {w["id"]: w for w in lists}
    sel = st.selectbox(
        "Watchlist", list(by_id), format_func=lambda i: by_id[i]["name"], key=f"wl_sel_{v}"
    )
    tickers = by_id[sel]["tickers"]

    try:
        summ = {s["ticker"]: s for s in fetch_summary()}
        all_t = [s["ticker"] for s in fetch_symbols()]
    except Exception:
        st.warning("Prices unavailable.")
        summ, all_t = {}, []

    stale = [t for t in tickers if summ.get(t, {}).get("as_of") and is_stale(summ[t]["as_of"])]
    if stale:
        st.warning("Stale data: " + ", ".join(stale))

    if tickers:
        rows = [
            {
                "Ticker": t,
                "Name": summ.get(t, {}).get("name"),
                "As of": summ.get(t, {}).get("as_of"),
                "Close": summ.get(t, {}).get("close"),
                "Change %": summ.get(t, {}).get("change_pct"),
            }
            for t in tickers
        ]
        st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, use_container_width=True)
    else:
        st.caption("Empty watchlist.")

    c1, c2 = st.columns(2)
    avail = [t for t in all_t if t not in tickers]
    add = c1.selectbox("Add symbol", avail, index=None, key=f"wl_add_{sel}_{v}")
    if c1.button("Add", key=f"wl_add_btn_{sel}_{v}") and add:
        r = api("POST", f"/watchlists/{sel}/items", json={"ticker": add})
        if r.status_code == 201:
            _bump()
            st.rerun()
        else:
            _err(r)

    rem = c2.multiselect("Remove symbols", tickers, key=f"wl_rem_{sel}_{v}")
    if c2.button("Remove", key=f"wl_rem_btn_{sel}_{v}") and rem:
        for t in rem:
            api("DELETE", f"/watchlists/{sel}/items/{quote(t, safe='')}")
        _bump()
        st.rerun()

    if st.button("Delete watchlist", key=f"wl_del_{sel}_{v}"):
        r = api("DELETE", f"/watchlists/{sel}")
        if r.status_code == 204:
            _bump()
            st.rerun()
        else:
            _err(r)


def _alerts():
    try:
        symbols = [s["ticker"] for s in fetch_symbols()]
    except Exception:
        st.error("Cannot reach the API.")
        return

    with st.expander("New alert"):
        c1, c2, c3 = st.columns(3)
        t = c1.selectbox("Symbol", symbols, key="al_sym")
        cond = c2.radio("Condition", ["above", "below"], horizontal=True, key="al_cond")
        thr = c3.number_input(
            "Threshold", min_value=0.01, value=100.0, step=1.0, format="%.2f", key="al_thr"
        )
        if st.button("Create alert", key="al_create"):
            r = api("POST", "/alerts", json={"ticker": t, "condition": cond, "threshold": thr})
            if r.status_code == 201:
                st.rerun()
            else:
                _err(r)

    st.caption("Evaluated once daily after US close, against the latest stored close.")

    resp = api("GET", "/alerts")
    if resp.status_code != 200:
        _err(resp)
        return
    alerts = resp.json()
    trig = [a for a in alerts if a["status"] == "triggered"]
    if trig:
        st.warning(f"{len(trig)} alert(s) triggered.")
    if not alerts:
        st.caption("No alerts.")

    labels = {"active": "Disable", "disabled": "Enable", "triggered": "Re-arm"}
    for a in alerts:
        cols = st.columns(6)
        cols[0].write(a["ticker"])
        cols[1].write(a["condition"])
        cols[2].write(f'{a["threshold"]:.2f}')
        cols[3].write(a["status"])
        new = "disabled" if a["status"] == "active" else "active"
        if cols[4].button(labels[a["status"]], key=f'al_t_{a["id"]}'):
            r = api("PATCH", f'/alerts/{a["id"]}', json={"status": new})
            if r.status_code == 200:
                st.rerun()
            else:
                _err(r)
        if cols[5].button("Delete", key=f'al_d_{a["id"]}'):
            r = api("DELETE", f'/alerts/{a["id"]}')
            if r.status_code == 204:
                st.rerun()
            else:
                _err(r)

    ev = api("GET", "/alerts/events")
    if ev.status_code == 200 and ev.json():
        st.subheader("Triggered alerts")
        df = pd.DataFrame(ev.json())[
            ["triggered_at", "ticker", "condition", "threshold", "price_at_trigger", "price_date"]
        ]
        df.columns = ["Triggered at", "Symbol", "Condition", "Threshold", "Close", "Price date"]
        st.dataframe(df, hide_index=True, use_container_width=True)


def render_watchlist():
    t1, t2 = st.tabs(["Watchlists", "Alerts"])
    with t1:
        _watchlists()
    with t2:
        _alerts()