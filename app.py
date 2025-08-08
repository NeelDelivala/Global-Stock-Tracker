import streamlit as st
import yfinance as yf
import pandas_ta as ta
import plotly.graph_objects as go
import pandas as pd

# Page config
st.set_page_config(page_title="Stock Ticker Viewer", layout="wide")
st.title("📈 Stock Ticker Viewer with SMA / EMA / RSI")

# Exchange selector
exchange = st.selectbox("Select Exchange", [
    "NASDAQ/NYSE (USA)",
    "NSE (India)",
    "BSE (India)",
    "LSE (UK)",
    "TSE (Japan)",
    "HKEX (Hong Kong)"
])
suffix_info = {
    "NASDAQ/NYSE (USA)": "No suffix needed (e.g., AAPL, MSFT)",
    "NSE (India)": "Add `.NS` (e.g., RELIANCE.NS, INFY.NS)",
    "BSE (India)": "Add `.BO` (e.g., TCS.BO)",
    "LSE (UK)": "Add `.L` (e.g., VOD.L)",
    "TSE (Japan)": "Add `.T` (e.g., 7203.T for Toyota)",
    "HKEX (Hong Kong)": "Add `.HK` (e.g., 0700.HK for Tencent)"
}
st.info(f"ℹ️ Example ticker format: {suffix_info[exchange]}")

exchange_suffix = {
    "NASDAQ/NYSE (USA)": "",
    "NSE (India)": ".NS",
    "BSE (India)": ".BO",
    "LSE (UK)": ".L",
    "TSE (Japan)": ".T",
    "HKEX (Hong Kong)": ".HK"
}

ticker = st.text_input("Enter Stock Ticker (e.g., AAPL, INFY, RELIANCE):", "AAPL")
full_ticker = ticker.upper() + exchange_suffix[exchange]

# Step 1: Try detecting currency from Yahoo Finance
try:
    stock_currency = yf.Ticker(full_ticker).fast_info.get("currency")
except:
    stock_currency = None

# Step 2: Manual fallback based on known suffixes
exchange_currency_map = {
    ".NS": "INR",  # NSE India
    ".BO": "INR",  # BSE India
    ".L": "GBP",   # London
    ".T": "JPY",   # Tokyo
    ".HK": "HKD",  # Hong Kong
}
# Inputs

col1, col2 = st.columns(2)
with col1:
    period = st.selectbox("Data Period", ["1mo", "3mo", "6mo", "1y", "2y", "5y","YTD","Max"], index=2)
with col2:
    valid_intervals = {
    "YTD": ["1d", "1wk", "1mo"],
    "Max": ["1d", "1wk", "1mo"],
    "default": ["1d","1wk" ,"1mo", "1y"]
    }
    if period == "Max":
        allowed_intervals = valid_intervals["Max"]
    elif period == "YTD":
        allowed_intervals = valid_intervals["YTD"]
    else:
        allowed_intervals = valid_intervals["default"]

    interval = st.selectbox("Interval", allowed_intervals, index=0)


indicator_mode = st.radio(
    "Select Indicator Mode:",
    ["3 SMAs (20, 50, 100)", "1 SMA + 1 EMA"]
)

# Data fetching
if ticker:
    if period == "YTD":
        full_data = yf.download(ticker, period="max", interval=interval)
        current_year = pd.Timestamp.now().year
        data = full_data[full_data.index.year == current_year]
        
    elif period == "Max":
        data = yf.download(ticker, period="max", interval=interval)
    else:
        data = yf.download(ticker, period=period, interval=interval)


    # ✅ Flatten multi-index columns (important!)
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)

    # ✅ Convert to numeric to avoid hidden string errors
    for col in ["Open", "High", "Low", "Close"]:
        data[col] = pd.to_numeric(data[col], errors='coerce')

    if data.empty or data["Close"].isnull().all():
        st.warning("No usable price data found.")
    else:
        # Compute indicators
        data["SMA20"] = data["Close"].rolling(20).mean()
        data["SMA50"] = data["Close"].rolling(50).mean()
        data["SMA100"] = data["Close"].rolling(100).mean()
        data["EMA12"] = data["Close"].ewm(span=12, adjust=False).mean()
        data["RSI"] = ta.rsi(data["Close"], length=14)

        # ✅ Drop rows with NaNs in visible indicators
        data = data.dropna(subset=["Open", "High", "Low", "Close"])

        # ----- CANDLESTICK + INDICATORS -----
        st.subheader(f"{ticker.upper()} Candlestick Chart ({stock_currency}) with Moving Averages")
        fig = go.Figure()

        # Candlestick
        fig.add_trace(go.Candlestick(
            x=data.index,
            open=data["Open"], high=data["High"],
            low=data["Low"], close=data["Close"],
            name="Candlestick", increasing_line_color="green", decreasing_line_color="red"
        ))

        # Close Price line (requested)
        fig.add_trace(go.Scatter(
            x=data.index, y=data["Close"],
            name="Close Price", line=dict(color="black", width=1, dash='dot')
        ))

        # Indicators
        if indicator_mode == "3 SMAs (20, 50, 100)":
            fig.add_trace(go.Scatter(x=data.index, y=data["SMA20"], name="SMA20", line=dict(color="blue", width=1.5)))
            fig.add_trace(go.Scatter(x=data.index, y=data["SMA50"], name="SMA50", line=dict(color="orange", width=1.5)))
            fig.add_trace(go.Scatter(x=data.index, y=data["SMA100"], name="SMA100", line=dict(color="purple", width=1.5)))
        else:
            fig.add_trace(go.Scatter(x=data.index, y=data["SMA20"], name="SMA20", line=dict(color="blue", width=1.5)))
            fig.add_trace(go.Scatter(x=data.index, y=data["EMA12"], name="EMA12", line=dict(color="red", width=1.5)))

        fig.update_layout(
            height=600, hovermode="x unified",
            xaxis_rangeslider_visible=False,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        st.plotly_chart(fig, use_container_width=True)

        # ----- RSI CHART -----
        st.subheader("RSI Chart")
        rsi_fig = go.Figure()
        rsi_fig.add_trace(go.Scatter(x=data.index, y=data["RSI"], name="RSI", line=dict(color="purple")))
        rsi_fig.add_hline(y=70, line_dash="dot", line_color="red", annotation_text="Overbought")
        rsi_fig.add_hline(y=30, line_dash="dot", line_color="green", annotation_text="Oversold")
        rsi_fig.update_layout(height=300, yaxis=dict(range=[0, 100]), hovermode="x unified")
        st.plotly_chart(rsi_fig, use_container_width=True)
