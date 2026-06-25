import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

st.set_page_config(page_title="Stock Viewer", page_icon="📈", layout="wide")

st.title("📈 Stock Viewer")
st.markdown("Enter a stock ticker to see price charts and key info.")

# --- Sidebar controls ---
with st.sidebar:
    st.header("Settings")
    ticker = st.text_input("Stock Ticker Symbol", value="AAPL", help="e.g. AAPL, TSLA, MSFT, SPY").upper().strip()
    period = st.selectbox(
        "Time Period",
        options=["1mo", "3mo", "6mo", "1y", "2y", "5y"],
        index=2,
        format_func=lambda x: {
            "1mo": "1 Month", "3mo": "3 Months", "6mo": "6 Months",
            "1y": "1 Year", "2y": "2 Years", "5y": "5 Years"
        }[x],
    )
    chart_type = st.radio("Chart Type", ["Line", "Candlestick"])
    show_volume = st.checkbox("Show Volume", value=True)

if not ticker:
    st.info("Enter a ticker symbol in the sidebar to get started.")
    st.stop()

# --- Fetch data ---
with st.spinner(f"Loading data for {ticker}..."):
    stock = yf.Ticker(ticker)
    hist = stock.history(period=period)
    info = stock.info

if hist.empty:
    st.error(f"No data found for ticker **{ticker}**. Please check the symbol and try again.")
    st.stop()

# --- Key stats row ---
name = info.get("longName", ticker)
current_price = info.get("currentPrice") or info.get("regularMarketPrice") or hist["Close"].iloc[-1]
prev_close = info.get("regularMarketPreviousClose") or hist["Close"].iloc[-2]
change = current_price - prev_close
change_pct = (change / prev_close) * 100
market_cap = info.get("marketCap")
volume = info.get("regularMarketVolume") or hist["Volume"].iloc[-1]
week_high = info.get("fiftyTwoWeekHigh")
week_low = info.get("fiftyTwoWeekLow")

st.subheader(f"{name} ({ticker})")

col1, col2, col3, col4, col5 = st.columns(5)
color = "normal" if change >= 0 else "inverse"
col1.metric("Current Price", f"${current_price:,.2f}", f"{change:+.2f} ({change_pct:+.2f}%)", delta_color=color)
col2.metric("Prev. Close", f"${prev_close:,.2f}")
col3.metric("Volume", f"{volume:,}" if volume else "N/A")
if market_cap:
    col4.metric("Market Cap", f"${market_cap / 1e9:.2f}B" if market_cap >= 1e9 else f"${market_cap / 1e6:.2f}M")
if week_high and week_low:
    col5.metric("52-Wk Range", f"${week_low:.2f} – ${week_high:.2f}")

st.divider()

# --- Chart ---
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
    colors = ["#ef4444" if hist["Close"].iloc[i] < hist["Open"].iloc[i] else "#22c55e"
              for i in range(len(hist))]
    fig.add_trace(go.Bar(
        x=hist.index, y=hist["Volume"], name="Volume",
        marker_color=colors, showlegend=False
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

st.plotly_chart(fig, use_container_width=True)

# --- Historical data table ---
with st.expander("View Raw Data"):
    display = hist[["Open", "High", "Low", "Close", "Volume"]].copy()
    display.index = display.index.date
    display.index.name = "Date"
    for col in ["Open", "High", "Low", "Close"]:
        display[col] = display[col].map("${:.2f}".format)
    display["Volume"] = display["Volume"].map("{:,}".format)
    st.dataframe(display, use_container_width=True)
