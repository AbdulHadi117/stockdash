import datetime as dt
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from config import BACKEND_URL as API_URL

WHITE = "#FFFFFF"
GRID = "rgba(255,255,255,0.15)"
GREEN = "#6FCF97"
RED = "#FF8080"
SERIES = ["#FFFFFF", "#D3C4D3", "#E0B9A8", "#B5A3B5"]
DASHES = ["solid", "dash", "dot", "dashdot"]


def _style(fig, **layout):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=WHITE),
        **layout,
    )
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    return fig

STALE_DAYS = 4


def is_stale(d) -> bool:
    if isinstance(d, str):
        d = dt.date.fromisoformat(d[:10])
    return (dt.date.today() - d).days > STALE_DAYS


@st.cache_data(ttl=300)
def fetch_symbols():
    r = requests.get(f"{API_URL}/symbols", timeout=10)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=300)
def fetch_summary():
    r = requests.get(f"{API_URL}/market/summary", timeout=10)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=300)
def fetch_prices(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    r = requests.get(
        f"{API_URL}/symbols/{quote(ticker, safe='')}/prices",
        params={"start": start.isoformat(), "end": end.isoformat()},
        timeout=15,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")


def _price_chart(df: pd.DataFrame, ticker: str, kind: str):
    fig = go.Figure()
    if kind == "Candlestick":
        fig.add_trace(
            go.Candlestick(
                x=df.index,
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name=ticker,
                increasing_line_color=GREEN,
                decreasing_line_color=RED
            )
        )
        fig.update_layout(xaxis_rangeslider_visible=False)
    else:
        fig.add_trace(
            go.Scatter(x=df.index, y=df["adj_close"], mode="lines", name=ticker, line=dict(color=SERIES[0], width=2))
        )
    return _style(
        fig, title=f"{ticker} price", height=420, margin=dict(l=10, r=10, t=40, b=10)
    )


def render_market():
    try:
        symbols = fetch_symbols()
    except requests.RequestException:
        st.error("Cannot reach the API.")
        return

    tickers = [s["ticker"] for s in symbols]
    if not tickers:
        fetch_symbols.clear()
        fetch_summary.clear()
        st.info(
            "Market data is loading. First start can take a few minutes; refresh shortly."
        )
        return

    # Shared Controls (persists across tabs)
    c1, c2 = st.columns([1, 2])
    ticker = c1.selectbox("Symbol", tickers, key="mk_symbol")
    today = dt.date.today()
    rng = c2.date_input(
        "Date range",
        value=(today - dt.timedelta(days=365), today),
        min_value=today - dt.timedelta(days=365 * 6),
        max_value=today,
        key="mk_range",
    )

    if not isinstance(rng, tuple) or len(rng) != 2:
        st.info("Select a start and end date.")
        return
    start, end = rng

    # Create the three navigation tabs
    tab_data, tab_charts, tab_vol = st.tabs(
        ["Market Data", "Price & Returns", "Volatility & Comparison"]
    )

    # --- TAB 1: SUMMARY & RAW DATA ---
    with tab_data:
        st.subheader("Market Overview")
        try:
            summ = pd.DataFrame(fetch_summary())
            if summ.empty:
                fetch_summary.clear()
                st.info("Prices are loading. Refresh shortly.")
            else:
                stale = [
                    t for t, d in zip(summ["ticker"], summ["as_of"]) if is_stale(d)
                ]
                if stale:
                    st.warning(
                        "Stale data (latest close older than 4 days): "
                        + ", ".join(stale)
                    )
                summ = summ.rename(
                    columns={
                        "ticker": "Ticker",
                        "name": "Name",
                        "as_of": "As of",
                        "close": "Close",
                        "prev_close": "Prev close",
                        "change_pct": "Change %",
                    }
                )
                st.dataframe(summ.round(2), hide_index=True, use_container_width=True)
        except requests.RequestException:
            st.warning("Summary unavailable.")

    # Fetch selected ticker prices for Tabs 2 & 3
    try:
        df = fetch_prices(ticker, start, end)
    except requests.RequestException:
        st.error("Failed to load prices.")
        return

    if df.empty:
        fetch_prices.clear()
        st.warning("No data for this range.")
        return

    last = df.index.max().date()
    if (today - last).days > STALE_DAYS:
        st.warning(f"Data for {ticker} may be stale. Latest stored date: {last}.")

    # Also show the selected ticker's historical data table in Tab 1
    with tab_data:
        st.subheader(f"{ticker} Historical Data")
        st.dataframe(
            df.sort_index(ascending=False).round(2), use_container_width=True
        )

    # --- TAB 2: LINE/CANDLESTICK & DAILY RETURNS ---
    with tab_charts:
        kind = st.radio(
            "Chart Type", ["Line", "Candlestick"], horizontal=True, key="mk_kind"
        )
        st.plotly_chart(_price_chart(df, ticker, kind), use_container_width=True, theme=None)

        # Returns (adjusted close)
        ret = df["adj_close"].pct_change().dropna() * 100
        fig_ret = go.Figure(
            go.Bar(
                x=ret.index,
                y=ret.values,
                name="Daily return %",
                marker_color=[GREEN if v >= 0 else RED for v in ret.values],
            )
        )
        _style(fig_ret, title="Daily returns (%)", height=300, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_ret, use_container_width=True, theme=None)

    # --- TAB 3: VOLATILITY & COMPARISON ---
    with tab_vol:
        # Rolling volatility (annualized)
        win = st.selectbox(
            "Volatility window (days)", [10, 20, 30, 60], index=1, key="mk_win"
        )
        vol = (
            df["adj_close"].pct_change().rolling(win).std() * np.sqrt(252) * 100
        ).dropna()

        if vol.empty:
            st.info("Range too short for this window.")
        else:
            fig_vol = go.Figure(go.Scatter(x=vol.index, y=vol.values, mode="lines", line=dict(color=SERIES[1], width=2)))
            _style(fig_vol,
                title=f"{win}-day rolling volatility (annualized %)",
                height=300,
                margin=dict(l=10, r=10, t=40, b=10),
            )
            st.plotly_chart(fig_vol, use_container_width=True, theme=None)

        st.divider()

        # Normalized comparison
        st.subheader("Normalized comparison (base 100)")
        defaults = [t for t in ("^GSPC", "^DJI", "^IXIC") if t in tickers]
        picks = st.multiselect("Symbols", tickers, default=defaults, key="mk_cmp")

        if len(picks) >= 2:
            frames = {}
            for t in picks:
                d = fetch_prices(t, start, end)
                if not d.empty:
                    frames[t] = d["adj_close"]

            if len(frames) >= 2:
                comb = pd.concat(frames, axis=1).dropna()
                if comb.empty:
                    st.info("No overlapping dates.")
                else:
                    norm = comb / comb.iloc[0] * 100
                    fig_cmp = go.Figure()
                    for i, col in enumerate(norm.columns):
                        fig_cmp.add_trace(
                            go.Scatter(
                                x=norm.index, y=norm[col], mode="lines", name=col, line=dict(color=SERIES[i % 4], dash=DASHES[i % 4], width=2)
                            )
                        )
                    _style(fig_cmp,
                        height=380, margin=dict(l=10, r=10, t=10, b=10)
                    )
                    st.plotly_chart(fig_cmp, use_container_width=True, theme=None)
                    st.caption("Only dates present in all selected symbols are shown.")
            else:
                st.caption("Not enough valid data for the selected symbols.")
        else:
            st.caption("Select at least 2 symbols.")
