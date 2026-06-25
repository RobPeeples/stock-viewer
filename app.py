import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import datetime
from streamlit_autorefresh import st_autorefresh
from db import init_db, create_user, verify_user, get_watchlist, add_ticker, remove_ticker

st.set_page_config(page_title="StockWatch", page_icon="📈", layout="wide")
init_db()

for k, v in [("logged_in", False), ("user_id", None), ("username", "")]:
    if k not in st.session_state:
        st.session_state[k] = v


@st.cache_data(ttl=3600)
def get_company_name(ticker):
    try:
        return yf.Ticker(ticker).info.get("longName", ticker)
    except Exception:
        return ticker


# ── Sidebar ───────────────────────────────────────────────────────────
with st.sidebar:
    if st.session_state.logged_in:
        st.markdown(f"👤 **{st.session_state.username}**")
        if st.button("Log Out", use_container_width=True):
            st.session_state.update(logged_in=False, user_id=None, username="")
            st.rerun()
    else:
        login_tab, reg_tab = st.tabs(["Log In", "Register"])
        with login_tab:
            lu = st.text_input("Username", key="lu")
            lp = st.text_input("Password", type="password", key="lp")
            if st.button("Log In", use_container_width=True, key="login_btn"):
                uid, err = verify_user(lu, lp)
                if uid:
                    st.session_state.update(logged_in=True, user_id=uid, username=lu)
                    st.rerun()
                else:
                    st.error(err)
        with reg_tab:
            ru = st.text_input("Username", key="ru")
            rp = st.text_input("Password", type="password", key="rp")
            rp2 = st.text_input("Confirm Password", type="password", key="rp2")
            if st.button("Create Account", use_container_width=True, key="reg_btn"):
                if rp != rp2:
                    st.error("Passwords do not match.")
                elif len(ru) < 3:
                    st.error("Username must be at least 3 characters.")
                elif len(rp) < 6:
                    st.error("Password must be at least 6 characters.")
                else:
                    ok, err = create_user(ru, rp)
                    if ok:
                        st.success("Account created! Please log in.")
                    else:
                        st.error(err)

    st.divider()
    st.header("Settings")
    ticker = st.text_input(
        "Stock Ticker", value="AAPL", help="e.g. AAPL, TSLA, MSFT, SPY"
    ).upper().strip()
    period = st.selectbox(
        "Time Period",
        options=["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"],
        index=0,
        format_func=lambda x: {
            "1d": "Today (Live)", "5d": "5 Days", "1mo": "1 Month",
            "3mo": "3 Months", "6mo": "6 Months", "1y": "1 Year",
            "2y": "2 Years", "5y": "5 Years",
        }[x],
    )
    chart_type = st.radio("Chart Type", ["Candlestick", "Line"])
    show_volume = st.checkbox("Show Volume", value=True)

    st.divider()
    refresh_labels = {"Off": 0, "15 sec": 15, "30 sec": 30, "1 min": 60, "5 min": 300}
    refresh_sel = st.selectbox("Auto-Refresh", list(refresh_labels.keys()), index=0)
    refresh_ms = refresh_labels[refresh_sel] * 1000

if refresh_ms > 0:
    st_autorefresh(interval=refresh_ms, key="chart_refresh")

# ── Page header ───────────────────────────────────────────────────────
st.title("📈 StockWatch")
st.markdown("Enter a stock ticker to see price charts and key info.")

if st.session_state.logged_in:
    chart_tab, watchlist_tab = st.tabs(["📊 Chart", "⭐ Watchlist"])
else:
    chart_tab = st.container()

# ── Chart ─────────────────────────────────────────────────────────────
with chart_tab:
    if not ticker:
        st.info("Enter a ticker symbol in the sidebar to get started.")
    else:
        with st.spinner(f"Loading {ticker}..."):
            stock = yf.Ticker(ticker)
            hist_interval = "1m" if period == "1d" else "1d"
            hist_period = "7d" if period == "1d" else period
            hist = stock.history(period=hist_period, interval=hist_interval)
            info = stock.info

        if hist.empty:
            st.error(f"No data found for **{ticker}**. Check the symbol and try again.")
        else:
            name = info.get("longName", ticker)
            current_price = (
                info.get("currentPrice")
                or info.get("regularMarketPrice")
                or hist["Close"].iloc[-1]
            )
            prev_close = info.get("regularMarketPreviousClose") or (
                hist["Close"].iloc[-2] if len(hist) > 1 else hist["Close"].iloc[-1]
            )
            change = current_price - prev_close
            change_pct = (change / prev_close) * 100
            market_cap = info.get("marketCap")
            volume = info.get("regularMarketVolume") or hist["Volume"].iloc[-1]
            week_high = info.get("fiftyTwoWeekHigh")
            week_low = info.get("fiftyTwoWeekLow")

            hdr_col, btn_col = st.columns([4, 1])
            with hdr_col:
                st.subheader(f"{name} ({ticker})")
                if period == "1d":
                    st.caption(f"Last updated: {datetime.datetime.now().strftime('%I:%M:%S %p')}")
            if st.session_state.logged_in:
                with btn_col:
                    wl = get_watchlist(st.session_state.user_id)
                    if ticker in wl:
                        if st.button("★ In Watchlist", use_container_width=True):
                            remove_ticker(st.session_state.user_id, ticker)
                            st.rerun()
                    else:
                        if st.button("☆ Add to Watchlist", use_container_width=True):
                            add_ticker(st.session_state.user_id, ticker)
                            st.rerun()

            col1, col2, col3, col4, col5 = st.columns(5)
            delta_color = "normal" if change >= 0 else "inverse"
            col1.metric("Current Price", f"${current_price:,.2f}", f"{change:+.2f} ({change_pct:+.2f}%)", delta_color=delta_color)
            col2.metric("Prev. Close", f"${prev_close:,.2f}")
            col3.metric("Volume", f"{volume:,}" if volume else "N/A")
            if market_cap:
                col4.metric("Market Cap", f"${market_cap/1e9:.2f}B" if market_cap >= 1e9 else f"${market_cap/1e6:.2f}M")
            if week_high and week_low:
                col5.metric("52-Wk Range", f"${week_low:.2f} – ${week_high:.2f}")

            st.divider()

            if show_volume:
                fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                                    vertical_spacing=0.05, row_heights=[0.75, 0.25])
            else:
                fig = make_subplots(rows=1, cols=1)

            if chart_type == "Candlestick":
                fig.add_trace(go.Candlestick(
                    x=hist.index, open=hist["Open"], high=hist["High"],
                    low=hist["Low"], close=hist["Close"], name="Price"
                ), row=1, col=1)
            else:
                fig.add_trace(go.Scatter(
                    x=hist.index, y=hist["Close"], mode="lines",
                    name="Close Price", line=dict(color="#00b4d8", width=2),
                    fill="tozeroy", fillcolor="rgba(0,180,216,0.08)"
                ), row=1, col=1)

            if show_volume:
                vol_colors = [
                    "#ef4444" if hist["Close"].iloc[i] < hist["Open"].iloc[i] else "#22c55e"
                    for i in range(len(hist))
                ]
                fig.add_trace(go.Bar(
                    x=hist.index, y=hist["Volume"], name="Volume",
                    marker_color=vol_colors, showlegend=False
                ), row=2, col=1)

            fig.update_layout(
                height=550,
                xaxis_rangeslider_visible=False,
                template="plotly_dark",
                margin=dict(l=10, r=10, t=10, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02),
            )
            fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
            if show_volume:
                fig.update_yaxes(title_text="Volume", row=2, col=1)

            if period == "1d" and not hist.empty:
                last_date = hist.index[-1].date()
                today_data = hist[hist.index.date == last_date]
                if not today_data.empty:
                    fig.update_xaxes(range=[today_data.index[0], today_data.index[-1]])

            st.plotly_chart(fig, use_container_width=True)

            with st.expander("View Raw Data"):
                display = hist[["Open", "High", "Low", "Close", "Volume"]].copy()
                if period == "1d":
                    display.index = display.index.strftime("%I:%M %p")
                    display.index.name = "Time"
                else:
                    display.index = display.index.date
                    display.index.name = "Date"
                for c in ["Open", "High", "Low", "Close"]:
                    display[c] = display[c].map("${:.2f}".format)
                display["Volume"] = display["Volume"].map("{:,}".format)
                st.dataframe(display, use_container_width=True)

# ── Watchlist ─────────────────────────────────────────────────────────
if st.session_state.logged_in:
    with watchlist_tab:
        st.subheader("My Watchlist")

        ctrl_col, live_col = st.columns([3, 2])
        with live_col:
            live_mode = st.toggle("Live Prices (15s refresh)", value=False)
        if live_mode:
            st_autorefresh(interval=15000, key="wl_live")

        add_col, btn_col = st.columns([4, 1])
        with add_col:
            new_t = st.text_input(
                "", placeholder="Add ticker (e.g. MSFT, TSLA)",
                label_visibility="collapsed", key="wl_add"
            ).upper().strip()
        with btn_col:
            if st.button("Add", use_container_width=True, key="wl_add_btn") and new_t:
                if not add_ticker(st.session_state.user_id, new_t):
                    st.warning(f"{new_t} is already in your watchlist.")
                st.rerun()

        wl_tickers = get_watchlist(st.session_state.user_id)

        if not wl_tickers:
            st.info("Your watchlist is empty. Add tickers above or use '☆ Add to Watchlist' on any stock chart.")
        else:
            st.caption(f"Updated: {datetime.datetime.now().strftime('%I:%M:%S %p')}")

            h1, h2, h3, h4, h5, h6 = st.columns([1.5, 3, 2, 2, 2, 1])
            for col, label in zip([h1, h2, h3, h4, h5], ["Ticker", "Company", "Price", "Change", "Change %"]):
                col.markdown(f"**{label}**")
            st.divider()

            for t in wl_tickers:
                try:
                    fi = yf.Ticker(t).fast_info
                    price = fi.last_price
                    prev = fi.previous_close
                    chg = price - prev
                    chg_pct = (chg / prev) * 100
                    company = get_company_name(t)
                    arrow = "▲" if chg >= 0 else "▼"
                    clr = "green" if chg >= 0 else "red"

                    c1, c2, c3, c4, c5, c6 = st.columns([1.5, 3, 2, 2, 2, 1])
                    c1.markdown(f"**{t}**")
                    c2.markdown(company[:28] if len(company) > 28 else company)
                    c3.markdown(f"${price:,.2f}")
                    c4.markdown(f":{clr}[{arrow} {abs(chg):,.2f}]")
                    c5.markdown(f":{clr}[{chg_pct:+.2f}%]")
                    if c6.button("✕", key=f"rm_{t}", help=f"Remove {t}"):
                        remove_ticker(st.session_state.user_id, t)
                        st.rerun()
                except Exception:
                    c1, c6 = st.columns([5, 1])
                    c1.markdown(f"**{t}** — data unavailable")
                    if c6.button("✕", key=f"rm_{t}"):
                        remove_ticker(st.session_state.user_id, t)
                        st.rerun()
