import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

st.set_page_config(page_title="국내 주식 대시보드", page_icon="📈", layout="wide")

STOCKS = {
    "삼성전자": "005930.KS",
    "SK하이닉스": "000660.KS",
    "LG에너지솔루션": "373220.KS",
    "삼성바이오로직스": "207940.KS",
    "현대차": "005380.KS",
    "POSCO홀딩스": "005490.KS",
    "카카오": "035720.KS",
    "NAVER": "035420.KS",
    "셀트리온": "068270.KS",
    "기아": "000270.KS",
}

st.title("📈 국내 주식 대시보드")
st.markdown("KOSPI 주요 종목 10개 실시간 분석")

# 사이드바
with st.sidebar:
    st.header("⚙️ 설정")
    period_map = {"1개월": "1mo", "3개월": "3mo", "6개월": "6mo", "1년": "1y", "2년": "2y"}
    selected_period_label = st.selectbox("기간 선택", list(period_map.keys()), index=2)
    selected_period = period_map[selected_period_label]

    selected_stocks = st.multiselect(
        "종목 선택",
        list(STOCKS.keys()),
        default=list(STOCKS.keys())[:5],
    )
    st.markdown("---")
    st.caption("데이터 출처: Yahoo Finance")

if not selected_stocks:
    st.warning("종목을 하나 이상 선택해주세요.")
    st.stop()

# 데이터 로딩
@st.cache_data(ttl=300)
def load_data(tickers: dict, period: str):
    data = {}
    info_data = {}
    for name, ticker in tickers.items():
        try:
            stock = yf.Ticker(ticker)
            hist = stock.history(period=period)
            if not hist.empty:
                data[name] = hist
                info = stock.info
                info_data[name] = {
                    "현재가": info.get("currentPrice") or info.get("regularMarketPrice"),
                    "52주 최고": info.get("fiftyTwoWeekHigh"),
                    "52주 최저": info.get("fiftyTwoWeekLow"),
                    "시가총액": info.get("marketCap"),
                    "PER": info.get("trailingPE"),
                    "배당수익률": info.get("dividendYield"),
                }
        except Exception:
            pass
    return data, info_data

with st.spinner("주식 데이터를 불러오는 중..."):
    selected_tickers = {k: STOCKS[k] for k in selected_stocks}
    hist_data, info_data = load_data(selected_tickers, selected_period)

if not hist_data:
    st.error("데이터를 불러오지 못했습니다.")
    st.stop()

# 현재가 요약 카드
st.subheader("📊 종목 현황")
cols = st.columns(min(len(selected_stocks), 5))
for i, name in enumerate(selected_stocks):
    if name not in hist_data:
        continue
    hist = hist_data[name]
    current = hist["Close"].iloc[-1]
    prev = hist["Close"].iloc[-2] if len(hist) > 1 else current
    change = current - prev
    change_pct = (change / prev) * 100

    with cols[i % 5]:
        color = "normal"
        delta_str = f"{change:+.0f} ({change_pct:+.2f}%)"
        st.metric(
            label=name,
            value=f"₩{current:,.0f}",
            delta=delta_str,
        )

st.markdown("---")

# 주가 추이 차트
st.subheader("📉 주가 추이 비교 (정규화)")
fig_norm = go.Figure()
for name in selected_stocks:
    if name not in hist_data:
        continue
    hist = hist_data[name]
    normalized = hist["Close"] / hist["Close"].iloc[0] * 100
    fig_norm.add_trace(go.Scatter(
        x=hist.index,
        y=normalized,
        mode="lines",
        name=name,
        hovertemplate=f"{name}<br>날짜: %{{x|%Y-%m-%d}}<br>기준가 대비: %{{y:.1f}}%<extra></extra>",
    ))
fig_norm.update_layout(
    yaxis_title="기준가 대비 (%)",
    xaxis_title="날짜",
    hovermode="x unified",
    height=420,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)
st.plotly_chart(fig_norm, use_container_width=True)

# 개별 캔들차트
st.subheader("🕯️ 개별 종목 캔들차트")
candle_stock = st.selectbox("종목 선택", [n for n in selected_stocks if n in hist_data])
if candle_stock:
    hist = hist_data[candle_stock]
    fig_candle = go.Figure(data=[go.Candlestick(
        x=hist.index,
        open=hist["Open"],
        high=hist["High"],
        low=hist["Low"],
        close=hist["Close"],
        increasing_line_color="#FF4B4B",
        decreasing_line_color="#1F77B4",
    )])
    fig_candle.update_layout(
        title=f"{candle_stock} 캔들차트",
        yaxis_title="가격 (₩)",
        xaxis_rangeslider_visible=False,
        height=420,
    )
    st.plotly_chart(fig_candle, use_container_width=True)

st.markdown("---")

# 거래량 차트
st.subheader("📦 거래량 추이")
vol_stock = st.selectbox("거래량 종목 선택", [n for n in selected_stocks if n in hist_data], key="vol")
if vol_stock:
    hist = hist_data[vol_stock]
    colors = ["#FF4B4B" if c >= o else "#1F77B4"
              for c, o in zip(hist["Close"], hist["Open"])]
    fig_vol = go.Figure(go.Bar(
        x=hist.index,
        y=hist["Volume"],
        marker_color=colors,
        hovertemplate="날짜: %{x|%Y-%m-%d}<br>거래량: %{y:,}<extra></extra>",
    ))
    fig_vol.update_layout(
        title=f"{vol_stock} 거래량",
        yaxis_title="거래량",
        height=300,
    )
    st.plotly_chart(fig_vol, use_container_width=True)

st.markdown("---")

# 수익률 히트맵
st.subheader("🔥 수익률 현황")
returns = {}
for name in selected_stocks:
    if name not in hist_data:
        continue
    hist = hist_data[name]
    ret_1w = (hist["Close"].iloc[-1] / hist["Close"].iloc[-6] - 1) * 100 if len(hist) >= 6 else None
    ret_1m = (hist["Close"].iloc[-1] / hist["Close"].iloc[-22] - 1) * 100 if len(hist) >= 22 else None
    ret_3m = (hist["Close"].iloc[-1] / hist["Close"].iloc[-66] - 1) * 100 if len(hist) >= 66 else None
    ret_total = (hist["Close"].iloc[-1] / hist["Close"].iloc[0] - 1) * 100
    returns[name] = {
        "1주": ret_1w,
        "1개월": ret_1m,
        "3개월": ret_3m,
        f"전체({selected_period_label})": ret_total,
    }

df_returns = pd.DataFrame(returns).T
df_returns = df_returns.apply(pd.to_numeric, errors="coerce")

fig_heat = px.imshow(
    df_returns,
    color_continuous_scale="RdYlGn",
    color_continuous_midpoint=0,
    text_auto=".1f",
    aspect="auto",
    labels=dict(color="수익률(%)"),
)
fig_heat.update_layout(height=350)
st.plotly_chart(fig_heat, use_container_width=True)

st.markdown("---")

# 종목 정보 테이블
st.subheader("📋 종목 기본 정보")
rows = []
for name in selected_stocks:
    if name not in info_data:
        continue
    info = info_data[name]
    market_cap = info["시가총액"]
    market_cap_str = f"{market_cap / 1e12:.2f}조" if market_cap else "-"
    div_yield = info["배당수익률"]
    div_str = f"{div_yield * 100:.2f}%" if div_yield else "-"
    per = info["PER"]
    per_str = f"{per:.1f}" if per else "-"
    rows.append({
        "종목": name,
        "현재가 (₩)": f"{info['현재가']:,.0f}" if info["현재가"] else "-",
        "52주 최고 (₩)": f"{info['52주 최고']:,.0f}" if info["52주 최고"] else "-",
        "52주 최저 (₩)": f"{info['52주 최저']:,.0f}" if info["52주 최저"] else "-",
        "시가총액": market_cap_str,
        "PER": per_str,
        "배당수익률": div_str,
    })

if rows:
    df_info = pd.DataFrame(rows).set_index("종목")
    st.dataframe(df_info, use_container_width=True)

st.caption(f"마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 데이터는 5분마다 자동 갱신됩니다.")
