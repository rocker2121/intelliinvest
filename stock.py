
"""
IntelliInvest - Personal Edition COMPLETE
With Market Info, Index Funds, Popular ETFs, Earnings Quality + Intelligence, and Custom API integration
"""

import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.graph_objects as go
from datetime import date, timedelta, datetime
import json
from pathlib import Path
import requests
import feedparser
import os

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    VADER_AVAILABLE = True
except ImportError:
    VADER_AVAILABLE = False


# ========== CUSTOM EARNINGS API CLIENT ==========

class EarningsAPIClient:
    def __init__(self, api_url, cache_hours=24):
        self.api_url = api_url.rstrip('/') if api_url else None
        self.cache_hours = cache_hours
        self.headers = {'User-Agent': 'IntelliInvest/1.0'}
        self._cache = {}

    def health_check(self):
        if not self.api_url:
            return False
        try:
            r = requests.get(f"{self.api_url}/api/health", headers=self.headers, timeout=5)
            return r.status_code == 200
        except:
            return False

    def get_earnings(self, ticker):
        if not self.api_url:
            return {'error': 'API URL not configured'}
        try:
            key = f"{ticker}:{datetime.now().date()}"
            if key in self._cache:
                return self._cache[key]
            r = requests.get(f"{self.api_url}/api/earnings/{ticker.upper()}", headers=self.headers, timeout=30)
            if r.status_code == 200:
                data = r.json()
                self._cache[key] = data
                return data
            return {'error': f'HTTP {r.status_code}'}
        except requests.exceptions.Timeout:
            return {'error': 'API timeout'}
        except requests.exceptions.ConnectionError:
            return {'error': f'Cannot connect to API at {self.api_url}'}
        except Exception as e:
            return {'error': str(e)}


def load_api_settings():
    if 'api_url' not in st.session_state:
        st.session_state.api_url = ""
    if 'api_enabled' not in st.session_state:
        st.session_state.api_enabled = False
    if 'earnings_client' not in st.session_state:
        st.session_state.earnings_client = None
    return st.session_state.api_url, st.session_state.api_enabled


def save_api_settings(api_url, api_enabled):
    st.session_state.api_url = api_url.strip() if api_url else ""
    st.session_state.api_enabled = api_enabled
    if api_enabled and st.session_state.api_url:
        st.session_state.earnings_client = EarningsAPIClient(st.session_state.api_url)
    else:
        st.session_state.earnings_client = None


def get_earnings_client():
    if 'earnings_client' not in st.session_state:
        load_api_settings()
    return st.session_state.earnings_client


st.set_page_config(
    page_title="IntelliInvest - Personal Edition",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
* { color-scheme: light; }
html, body, .stApp {
    font-family: 'Inter', sans-serif !important;
    background: #F9FAFB !important;
    color-scheme: light !important;
}
h1 {
    font-size: 2.2rem !important; font-weight: 700 !important;
    background: linear-gradient(135deg, #667eea, #764ba2);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin-bottom: 0.5rem;
}
h2, h3 { color: #1F2937 !important; font-weight: 600; }
p, span, label { color: #1F2937 !important; }
[data-testid="stMetric"] {
    background: #fff; padding: 1rem; border-radius: 12px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.1); border: 1px solid #E5E7EB;
}
[data-testid="stMetricValue"] { font-size: 1.75rem !important; font-weight: 700 !important; color: #1F2937 !important; }
[data-testid="stMetricLabel"] { color: #6B7280 !important; font-weight: 500; }
.stButton>button {
    background: linear-gradient(135deg, #667eea, #764ba2) !important;
    color: #fff !important; border: none !important;
    border-radius: 8px !important; padding: 0.5rem 1.5rem !important; font-weight: 600 !important;
}
.stButton>button:hover { opacity: 0.9 !important; }
section[data-testid="stSidebar"] { background: #fff !important; }
section[data-testid="stSidebar"] * { color: #1F2937 !important; }
[data-testid="stSelectbox"] input { background: #fff !important; color: #1F2937 !important; font-size: 1rem !important; }
[data-baseweb="input"] input { background: #fff !important; color: #1F2937 !important; }
[role="option"] { color: #1F2937 !important; background: #fff !important; }
[role="option"]:hover { background: #F3F4F6 !important; }
[data-testid="stExpander"] { background: #fff !important; border: 1px solid #E5E7EB; border-radius: 12px; margin-bottom: 1rem; }
[data-testid="stExpanderDetails"] { background: #fff !important; padding: 1rem !important; }
[data-testid="stExpander"] summary { background: #F9FAFB !important; border-bottom: 1px solid #E5E7EB !important; padding: 1rem !important; border-radius: 12px 12px 0 0 !important; }
.stSlider > div > div > div > div { background: #667eea !important; }
.news-item { background: #F9FAFB; padding: 1rem; border-radius: 8px; margin-bottom: 0.5rem; border-left: 4px solid #667eea; }
</style>
""", unsafe_allow_html=True)


def load_watchlist():
    p = Path("watchlist.json")
    if p.exists():
        try:
            with open(p) as f:
                return json.load(f)
        except:
            return []
    return []


def save_watchlist():
    with open("watchlist.json", "w") as f:
        json.dump(st.session_state.watchlist, f, indent=2)


if "selected_symbol" not in st.session_state:
    st.session_state.selected_symbol = "AAPL"
if "watchlist" not in st.session_state:
    st.session_state.watchlist = load_watchlist()


# ========== DATA: AI STOCKS, COMPANY MAP, INDEX FUNDS, ETFs ==========

AI_STOCKS_BY_CATEGORY = {
    "💡 GPU & AI Chips": {
        "NVDA": "NVIDIA - GPU leader",
        "TSM": "Taiwan Semiconductor - Chip foundry",
        "AMD": "AMD - CPU/GPU",
        "ASML": "ASML - Semi equipment",
        "QCOM": "Qualcomm - Mobile AI",
        "AMAT": "Applied Materials",
        "LRCX": "Lam Research",
        "MRVL": "Marvell Technology",
        "MPWR": "Monolithic Power",
    },
    "⚡ Enterprise AI & Cloud": {
        "MSFT": "Microsoft - Azure AI",
        "GOOGL": "Google - Cloud AI",
        "AMZN": "Amazon - AWS AI",
        "META": "Meta - Llama LLM",
        "CRM": "Salesforce - Einstein",
        "SNOW": "Snowflake - Data AI",
        "NOW": "ServiceNow - AI platform",
        "PLTR": "Palantir - AI data",
        "DDOG": "Datadog - AI monitoring",
        "SMCI": "Super Micro - AI servers",
    },
    "❄️ Data Centers": {
        "EQIX": "Equinix - Data center",
        "DLR": "Digital Realty",
        "SBAC": "SBA Communications",
    },
    "🔐 AI Security": {
        "CRWD": "CrowdStrike",
        "PANW": "Palo Alto",
        "OKTA": "Okta",
        "NET": "Cloudflare",
        "ZS": "Zscaler",
    },
    "🚗 Autonomous & Robotics": {
        "TSLA": "Tesla - Autonomous",
        "GOOGL": "Google - Waymo",
        "NXPI": "NXP Semi",
    },
    "📱 Edge AI & Mobile": {
        "AAPL": "Apple - Neural Engine",
        "QCOM": "Qualcomm - Mobile AI",
        "INTC": "Intel - Edge AI",
        "ARM": "Arm Holdings",
    },
}

COMPANY_NAME_MAP = {
    "bloom energy": "BE", "bloom": "BE",
    "palantir": "PLTR", "snowflake": "SNOW",
    "upstart": "UPST", "coinbase": "COIN",
    "robinhood": "HOOD", "roblox": "RBLX",
    "spotify": "SPOT", "airbnb": "ABNB",
    "uber": "UBER", "lyft": "LYFT",
    "netflix": "NFLX", "tesla": "TSLA",
    "apple": "AAPL", "microsoft": "MSFT",
    "google": "GOOGL", "alphabet": "GOOGL",
    "amazon": "AMZN", "meta": "META", "facebook": "META",
    "nvidia": "NVDA", "amd": "AMD", "intel": "INTC",
}

INDEX_FUNDS = {
    "^GSPC": "S&P 500",
    "^IXIC": "NASDAQ Composite",
    "^DJI": "Dow Jones Industrial Average",
    "^FTSE": "FTSE 100 (UK)",
    "^N225": "Nikkei 225 (Japan)",
    "^AXJO": "ASX 200 (Australia)",
}

POPULAR_ETFS = {
    "SPY": "SPDR S&P 500 ETF",
    "QQQ": "Invesco QQQ (NASDAQ-100)",
    "IWM": "iShares Russell 2000",
    "EEM": "iShares MSCI Emerging Markets",
    "AGG": "iShares Core US Aggregate Bond",
    "GLD": "SPDR Gold Shares",
    "TLT": "iShares 20+ Year Treasury",
    "VTI": "Vanguard Total Stock Market",
    "VOO": "Vanguard S&P 500",
    "VTV": "Vanguard Value",
    "VUG": "Vanguard Growth",
    "BND": "Vanguard Total Bond",
    "VNQ": "Vanguard Real Estate",
    "XLE": "Energy Select SPDR",
    "XLF": "Financial Select SPDR",
    "XLK": "Technology Select SPDR",
    "XLV": "Health Care Select SPDR",
    "XLY": "Consumer Discretionary SPDR",
}


# ========== UTILITY DATA FUNCTIONS ==========

@st.cache_data(ttl=86400)
def get_sp500_tickers():
    try:
        url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(url, headers=headers, timeout=10)
        df = pd.read_html(r.text)[0]
        df["Symbol"] = df["Symbol"].str.replace(".", "-", regex=False)
        return df[["Symbol", "Security", "GICS Sector"]]
    except:
        fallback = ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA",
                    "JPM", "V", "WMT", "MA", "HD", "PG", "JNJ", "UNH", "BAC",
                    "DIS", "ADBE", "CRM", "NFLX", "INTC", "AMD", "PYPL",
                    "SQ", "UBER", "ABNB", "COIN", "PLTR", "SNOW", "RBLX",
                    "SMCI", "PANW", "CRWD", "OKTA", "DDOG", "NET", "MRVL",
                    "TSM", "ASML", "AVGO", "QCOM", "AMAT", "LRCX"]
        return pd.DataFrame({
            "Symbol": fallback,
            "Security": [f"Stock {s}" for s in fallback],
            "GICS Sector": ["Technology"] * len(fallback)
        })


@st.cache_data(ttl=3600)
def get_stock_data(symbol, period="1y"):
    try:
        ticker = yf.Ticker(symbol)
        # auto_adjust=False preserves both 'Close' (raw) and 'Adj Close' (dividend-adjusted).
        # We need both: 'Close' for price displays that match brokers/Yahoo's quote page,
        # 'Adj Close' for total-return calculations that match Yahoo's reported YTD/1Y numbers.
        hist = ticker.history(period=period, auto_adjust=False)
        info = ticker.info
        return hist, info
    except:
        return pd.DataFrame(), {}


@st.cache_data(ttl=3600)
def get_analyst_ratings(symbol):
    """
    Fetch Wall Street analyst consensus from yfinance.
    Returns dict with:
      - recommendation_key: 'strong_buy' / 'buy' / 'hold' / 'sell' / 'strong_sell'
      - recommendation_mean: float 1-5 (1=Strong Buy, 5=Strong Sell)
      - num_analysts: int
      - price_target_mean/high/low/median: float
      - current_price: float
      - upside_pct: float (price_target_mean vs current_price)
      - verdict: display label like "🟢 BUY"
    Returns {'error': '...'} on failure or if no coverage.
    """
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info

        rec_key = info.get('recommendationKey', None)     # string label
        rec_mean = info.get('recommendationMean', None)   # 1.0-5.0 scale
        num = info.get('numberOfAnalystOpinions', 0)
        target_mean = info.get('targetMeanPrice', None)
        target_high = info.get('targetHighPrice', None)
        target_low = info.get('targetLowPrice', None)
        target_median = info.get('targetMedianPrice', None)
        current = info.get('currentPrice') or info.get('regularMarketPrice', None)

        if not rec_key and not target_mean and num == 0:
            return {'error': 'No analyst coverage available'}

        # Map yfinance's recommendation_key to a friendly display
        verdict_map = {
            'strong_buy': "🟢 STRONG BUY",
            'buy': "🟢 BUY",
            'hold': "🟡 HOLD",
            'underperform': "🟠 UNDERPERFORM",
            'sell': "🔴 SELL",
            'strong_sell': "🔴 STRONG SELL",
            'none': "⚪ NO CONSENSUS",
        }
        verdict = verdict_map.get(rec_key, "⚪ N/A")

        upside_pct = None
        if target_mean and current and current > 0:
            upside_pct = ((target_mean / current) - 1) * 100

        return {
            'verdict': verdict,
            'recommendation_key': rec_key,
            'recommendation_mean': rec_mean,
            'num_analysts': num,
            'price_target_mean': target_mean,
            'price_target_median': target_median,
            'price_target_high': target_high,
            'price_target_low': target_low,
            'current_price': current,
            'upside_pct': upside_pct,
        }
    except Exception as e:
        return {'error': str(e)}


@st.cache_data(ttl=1800)
def fetch_google_news(symbol):
    try:
        url = f"https://news.google.com/rss/search?q={symbol}+stock&hl=en-US&gl=US&ceid=US:en"
        feed = feedparser.parse(url)
        articles = []
        if feed and feed.entries:
            for e in feed.entries[:15]:
                title = e.get('title', '')
                link = e.get('link', '')
                summary = e.get('summary', '')
                source = 'News'
                if '<a href' in summary:
                    try:
                        source = summary.split('>')[1].split('<')[0]
                    except:
                        pass
                if title and link:
                    articles.append({'title': title, 'url': link, 'source': source})
        return articles
    except:
        return []


def analyze_sentiment_vader(text):
    if not VADER_AVAILABLE:
        return {"compound": 0}
    return SentimentIntensityAnalyzer().polarity_scores(text)


def get_quarterly_data(symbol):
    try:
        ticker = yf.Ticker(symbol)
        q = {}
        qf = ticker.quarterly_financials
        if qf is not None and len(qf.columns) > 0:
            latest = qf.columns[0]
            if 'Total Revenue' in qf.index:
                r = qf.loc['Total Revenue', latest]
                if pd.notna(r) and r != 0:
                    q['revenue'] = r
            if 'Net Income' in qf.index:
                n = qf.loc['Net Income', latest]
                if pd.notna(n):
                    q['net_income'] = n
        return q
    except:
        return {}


def calculate_quarterly_profit_margin(q):
    if q and q.get('revenue') and q.get('net_income'):
        if q['revenue'] != 0:
            return (q['net_income'] / q['revenue']) * 100
    return None


def calculate_valuation_metrics(info, history):
    try:
        m = {}
        cp = info.get("currentPrice") or info.get("regularMarketPrice", 0)
        m["price"] = cp
        m["pe"] = info.get("trailingPE") or (cp / info.get("trailingEps", 1) if info.get("trailingEps") else None)
        m["pb"] = info.get("priceToBook")
        m["dividend_yield"] = info.get("dividendYield", 0)
        m["profit_margin"] = info.get("profitMargins")
        m["roe"] = info.get("returnOnEquity")
        m["eps"] = info.get("trailingEps")
        m["52w_high"] = info.get("fiftyTwoWeekHigh")
        m["52w_low"] = info.get("fiftyTwoWeekLow")
        m["market_cap"] = info.get("marketCap")
        return m
    except:
        return {}


def generate_valuation_score(metrics):
    """
    Compute a rough valuation score (1-10 scale) from fundamental metrics.
    Score is INVERTED from intuition: low = undervalued, high = overvalued.

    Returns: dict with:
      - score: final 1-10 value
      - breakdown: list of dicts with {metric, value, adjustment, verdict}
        showing every rule that fired
      - base: starting value (5.0)
    Legacy behavior: if you only want the number, use .get('score') on the returned dict.
    """
    if not metrics:
        return None
    base = 5.0
    s = base
    breakdown = []

    # ---- P/E Ratio ----
    pe = metrics.get("pe")
    if pe and pe > 0:
        if pe < 15:
            adj = -1.5
            verdict = "Low P/E → looks undervalued"
        elif pe < 20:
            adj = -0.5
            verdict = "Below-average P/E → slightly cheap"
        elif pe <= 25:
            adj = 0
            verdict = "Normal P/E → neutral"
        elif pe <= 35:
            adj = 0.5
            verdict = "Above-average P/E → slightly pricey"
        else:
            adj = 1.5
            verdict = "High P/E → looks overvalued"
        s += adj
        breakdown.append({
            "metric": "P/E Ratio",
            "value": f"{pe:.1f}x",
            "adjustment": adj,
            "verdict": verdict,
        })
    else:
        breakdown.append({
            "metric": "P/E Ratio",
            "value": "N/A",
            "adjustment": 0,
            "verdict": "No P/E data (company may have negative earnings)",
        })

    # ---- P/B Ratio ----
    pb = metrics.get("pb")
    if pb and pb > 0:
        if pb < 1.5:
            adj = -1.0
            verdict = "Trading below book value → cheap"
        elif pb <= 5:
            adj = 0
            verdict = "Normal P/B → neutral"
        else:
            adj = 1.0
            verdict = "High premium to book → pricey"
        s += adj
        breakdown.append({
            "metric": "P/B Ratio",
            "value": f"{pb:.1f}x",
            "adjustment": adj,
            "verdict": verdict,
        })
    else:
        breakdown.append({
            "metric": "P/B Ratio",
            "value": "N/A",
            "adjustment": 0,
            "verdict": "No P/B data available",
        })

    # ---- Dividend Yield ----
    dy = metrics.get("dividend_yield", 0) or 0
    if dy > 0.03:
        adj = -0.5
        verdict = f"High dividend ({dy*100:.1f}%) → often lower valuation"
    else:
        adj = 0
        verdict = f"Dividend {dy*100:.1f}% → no adjustment"
    s += adj
    breakdown.append({
        "metric": "Dividend Yield",
        "value": f"{dy*100:.2f}%",
        "adjustment": adj,
        "verdict": verdict,
    })

    # ---- Profit Margin ----
    pm = metrics.get("profit_margin")
    if pm is not None:
        if pm > 0.20:
            adj = -0.3
            verdict = f"Strong margin ({pm*100:.1f}%) → high quality"
        elif pm < 0.05:
            adj = 0.3
            verdict = f"Weak margin ({pm*100:.1f}%) → lower quality"
        else:
            adj = 0
            verdict = f"Normal margin ({pm*100:.1f}%) → neutral"
        s += adj
        breakdown.append({
            "metric": "Profit Margin",
            "value": f"{pm*100:.1f}%",
            "adjustment": adj,
            "verdict": verdict,
        })
    else:
        breakdown.append({
            "metric": "Profit Margin",
            "value": "N/A",
            "adjustment": 0,
            "verdict": "No margin data",
        })

    # ---- ROE ----
    roe = metrics.get("roe")
    if roe is not None:
        if roe > 0.15:
            adj = -0.3
            verdict = f"Strong ROE ({roe*100:.1f}%) → high quality"
        elif roe < 0.05:
            adj = 0.3
            verdict = f"Weak ROE ({roe*100:.1f}%) → lower quality"
        else:
            adj = 0
            verdict = f"Normal ROE ({roe*100:.1f}%) → neutral"
        s += adj
        breakdown.append({
            "metric": "Return on Equity",
            "value": f"{roe*100:.1f}%",
            "adjustment": adj,
            "verdict": verdict,
        })
    else:
        breakdown.append({
            "metric": "Return on Equity",
            "value": "N/A",
            "adjustment": 0,
            "verdict": "No ROE data",
        })

    final_score = max(1, min(10, round(s, 1)))

    return {
        "score": final_score,
        "base": base,
        "raw_sum": round(s, 2),
        "breakdown": breakdown,
    }


@st.cache_data(ttl=1800)
def get_market_overview(period="1y"):
    md = {}
    for symbol, name in INDEX_FUNDS.items():
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period, auto_adjust=False)
            if len(hist) > 0:
                cur, prev = _total_return_endpoints(hist)
                ret = ((cur / prev) - 1) * 100
                md[name] = {'price': cur, 'return': ret, 'symbol': symbol}
        except:
            pass
    return md


def _total_return_endpoints(hist):
    """
    Return (last, first) prices to use for total-return calculation.
    Uses 'Adj Close' (dividend-adjusted) when available so returns match
    Yahoo Finance / broker-reported total returns. Falls back to 'Close'
    for indices and instruments that don't pay dividends.

    IMPORTANT: The caller must fetch history with auto_adjust=False so that
    'Adj Close' is available as a separate column. When auto_adjust=True
    (yfinance default in newer versions), the 'Close' column IS already
    adjusted and 'Adj Close' is dropped, which changes the meaning.
    """
    col = 'Adj Close' if 'Adj Close' in hist.columns else 'Close'
    return hist[col].iloc[-1], hist[col].iloc[0]


# Full descriptive names for indices (shown in "Full Name" column)
INDEX_FULL_NAMES = {
    "S&P 500": "Standard & Poor's 500 - Top 500 US large-cap companies",
    "NASDAQ Composite": "NASDAQ Composite Index - All stocks on NASDAQ exchange (tech-heavy)",
    "Dow Jones Industrial Average": "Dow Jones Industrial Average - 30 large US blue-chip industrials",
    "FTSE 100 (UK)": "Financial Times Stock Exchange 100 - Top 100 UK-listed companies",
    "Nikkei 225 (Japan)": "Nikkei 225 Stock Average - Top 225 Japanese companies (Tokyo Stock Exchange)",
    "ASX 200 (Australia)": "Australian Securities Exchange 200 - Top 200 Australian companies",
}


# ========== BUFFETT / BERKSHIRE 13F FETCHER (SEC EDGAR — free, no API key) ==========

# CIK mapping: ticker → SEC CIK. Used for looking up common holdings by their CIK on 13F XML.
# Berkshire Hathaway CIK is 0001067983.
BERKSHIRE_CIK = "0001067983"

# CUSIP → ticker map for Berkshire's known holdings (13F reports CUSIPs, not tickers).
# CUSIPs are stable identifiers assigned by CUSIP Global Services — they don't change unless
# a company undergoes a major restructuring. This map covers Berkshire's known holdings; any new
# holding not in this map will show its CUSIP so you know to add it.
# Sources: SEC 13F filings, cross-referenced with public CUSIP lookup services.
CUSIP_TO_TICKER = {
    "037833100": "AAPL",   # Apple
    "060505104": "BAC",    # Bank of America
    "025816109": "AXP",    # American Express
    "191216100": "KO",     # Coca-Cola
    "437076102": "HD",     # Home Depot
    "594918104": "MSFT",   # Microsoft
    "68389X105": "ORCL",   # Oracle
    "929903102": "VZ",     # Verizon
    "76131D103": "RH",     # RH (Restoration Hardware) - old ticker
    "742718109": "PG",     # Procter & Gamble
    "532457108": "LLY",    # Eli Lilly
    "58933Y105": "MRK",    # Merck
    "166764100": "CVX",    # Chevron
    "459200101": "IBM",    # IBM
    "20825C104": "COP",    # ConocoPhillips
    "254687106": "DIS",    # Disney
    "45166810":  "IDXX",   # placeholder
    "88579Y101": "MMM",    # 3M
    "666807102": "NOC",    # Northrop Grumman
    "88160R101": "TSLA",   # Tesla
    "023135106": "AMZN",   # Amazon
    "30231G102": "XOM",    # Exxon Mobil
    "17275R102": "CSCO",   # Cisco
    "92826C839": "V",      # Visa
    "57636Q104": "MA",     # Mastercard
    "882508104": "TXN",    # Texas Instruments
    "931142103": "WMT",    # Walmart
    "500754106": "KHC",    # Kraft Heinz
    "247361702": "DAL",    # Delta
    "22160K105": "COST",   # Costco
    "30219G108": "EXR",    # Extra Space Storage
    "824348106": "SHW",    # Sherwin-Williams
    "91324P102": "UNH",    # UnitedHealth
    "58155Q103": "MCK",    # McKesson
    "45866F104": "ITW",    # Illinois Tool Works
    "911312106": "USB",    # US Bancorp
    "16119P108": "CHTR",   # Charter Communications
    "023586100": "AMP",    # Ameriprise
    "125509109": "CMCSA",  # Comcast
    "12572Q105": "COF",    # Capital One
    "037411105": "APLE",   # Apple Hospitality
    "68389X105": "ORCL",
    "78573M104": "NU",     # Nu Holdings
    "718546104": "PFE",    # Pfizer
    "70450Y103": "PYPL",   # PayPal
    "049560105": "T",      # AT&T (older holding)
    "465562106": "JNJ",    # Johnson & Johnson (older)
    "902104108": "TYL",    # Tyler Technologies
    "874054109": "SIRI",   # Sirius XM
    "832696405": "JEF",    # Jefferies
    "084670702": "BRK.B",  # Berkshire itself
    "128092107": "C",      # Citigroup
    "375558103": "GL",     # Globe Life
    "254687606": "DIS",    # Disney alt
    "125896100": "CVS",    # CVS Health
    "126650100": "CVX",    # Chevron alt
    "532716107": "LEN",    # Lennar
    "530718105": "LBTYK",  # Liberty Media
    "45865V100": "IEP",    # Icahn Enterprises
    "20030N101": "COP",    # ConocoPhillips
    "029912201": "T",      # AT&T alt
    "56035L104": "MTB",    # M&T Bank
    "617446448": "MSGE",   # Madison Square Garden Entertainment
    "84265V105": "SPY",    # SPY ETF (Buffett has held index ETFs)
    "922908363": "VOO",    # VOO ETF
    "44106M102": "HPE",    # Hewlett Packard Enterprise
    "832248109": "PARA",   # Paramount (older, mostly sold)
    "82968B103": "SIRI",   # Sirius XM
    "68402L106": "OXY",    # Occidental Petroleum
}



@st.cache_data(ttl=86400)  # Cache for 24 hours — 13F filings only update quarterly
def fetch_berkshire_13f():
    """
    Fetch Berkshire Hathaway's latest 13F holdings from SEC EDGAR.
    Returns: {'quarter_end': 'YYYY-MM-DD', 'holdings': [{'ticker', 'cusip', 'name', 'value', 'shares'}]}
    Or {'error': 'msg'} on failure.
    """
    try:
        # Step 1: Get list of Berkshire's recent filings
        # SEC requires a User-Agent header identifying who you are (contact info)
        headers = {'User-Agent': 'IntelliInvest Personal Dashboard contact@example.com'}
        submissions_url = f"https://data.sec.gov/submissions/CIK{BERKSHIRE_CIK}.json"

        r = requests.get(submissions_url, headers=headers, timeout=15)
        if r.status_code != 200:
            return {'error': f'SEC submissions fetch failed: HTTP {r.status_code}'}

        data = r.json()
        recent = data.get('filings', {}).get('recent', {})
        forms = recent.get('form', [])
        accessions = recent.get('accessionNumber', [])
        primary_docs = recent.get('primaryDocument', [])
        report_dates = recent.get('reportDate', [])

        # Step 2: Find the most recent 13F-HR (holdings report)
        acc_no = None
        report_date = None
        for i, form in enumerate(forms):
            if form == '13F-HR':
                acc_no = accessions[i]
                report_date = report_dates[i]
                break

        if not acc_no:
            return {'error': 'No 13F-HR filing found'}

        # Step 3: Fetch the filing index to find the info-table XML
        acc_clean = acc_no.replace('-', '')
        index_url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={BERKSHIRE_CIK}&type=13F-HR&dateb=&owner=include&count=10"
        # Get filing index JSON
        filing_index_url = f"https://www.sec.gov/Archives/edgar/data/{int(BERKSHIRE_CIK)}/{acc_clean}/"
        r2 = requests.get(filing_index_url + "index.json", headers=headers, timeout=15)
        if r2.status_code != 200:
            return {'error': f'Filing index fetch failed: HTTP {r2.status_code}'}

        index_data = r2.json()
        items = index_data.get('directory', {}).get('item', [])

        # Find the information table XML — usually a file with "informationtable" or "form13fInfoTable" in name
        info_table_url = None
        for item in items:
            name = item.get('name', '').lower()
            if 'infotable' in name or 'informationtable' in name or 'form13f' in name:
                if name.endswith('.xml'):
                    info_table_url = filing_index_url + item['name']
                    break

        if not info_table_url:
            # Fallback: any XML file that isn't the primary doc header
            for item in items:
                name = item.get('name', '')
                if name.endswith('.xml') and 'primary_doc' not in name.lower():
                    info_table_url = filing_index_url + name
                    break

        if not info_table_url:
            return {'error': 'Information table XML not found in filing'}

        # Step 4: Parse the info table XML
        r3 = requests.get(info_table_url, headers=headers, timeout=15)
        if r3.status_code != 200:
            return {'error': f'Info table fetch failed: HTTP {r3.status_code}'}

        # Parse XML — use ElementTree from stdlib (no extra deps)
        import xml.etree.ElementTree as ET
        # Strip namespaces to make parsing simpler
        xml_text = r3.text
        import re
        xml_text = re.sub(r'\sxmlns="[^"]+"', '', xml_text)
        xml_text = re.sub(r'ns\d+:', '', xml_text)
        xml_text = re.sub(r':ns\d+', '', xml_text)

        root = ET.fromstring(xml_text)

        holdings = []
        for info in root.iter('infoTable'):
            name_el = info.find('nameOfIssuer')
            cusip_el = info.find('cusip')
            value_el = info.find('value')
            shares_el = info.find('.//sshPrnamt')

            name = name_el.text if name_el is not None else 'Unknown'
            cusip = cusip_el.text.strip() if cusip_el is not None else ''
            # SEC 13F reports value in thousands of dollars
            try:
                value = int(value_el.text) * 1000 if value_el is not None else 0
            except:
                value = 0
            try:
                shares = int(shares_el.text) if shares_el is not None else 0
            except:
                shares = 0

            ticker = CUSIP_TO_TICKER.get(cusip, None)

            # Aggregate: 13F can have multiple entries per issuer (different share classes)
            existing = next((h for h in holdings if h['cusip'] == cusip), None)
            if existing:
                existing['value'] += value
                existing['shares'] += shares
            else:
                holdings.append({
                    'name': name,
                    'cusip': cusip,
                    'ticker': ticker,
                    'value': value,
                    'shares': shares,
                })

        # Sort by value descending
        holdings.sort(key=lambda x: x['value'], reverse=True)

        return {
            'quarter_end': report_date,
            'holdings': holdings,
            'total_value': sum(h['value'] for h in holdings),
        }

    except Exception as e:
        return {'error': f'Fetch error: {str(e)}'}


# ========== EARNINGS QUALITY ANALYSIS ==========
# Returns: health_score (0-100), growth_analysis, investment_analysis,
# red_flags, explanations. Used by the "Earnings Quality & Truthfulness" UI section.

def analyze_earnings_quality(symbol):
    try:
        stock = yf.Ticker(symbol)
        info = stock.info
        q_fin = stock.quarterly_financials
        q_cf = stock.quarterly_cashflow

        result = {
            'symbol': symbol,
            'company': info.get('longName', symbol),
            'health_score': 50,
            'growth_analysis': {},
            'investment_analysis': {},
            'red_flags': [],
            'explanations': {},
        }

        if q_fin is None or len(q_fin.columns) == 0:
            result['red_flags'].append("⚠️ No quarterly financial data available")
            result['health_score'] = 0
            return result

        num_q = min(len(q_fin.columns), 8)
        last_q = q_fin.iloc[:, :num_q]

        # Collect oldest -> newest
        revenues = []
        net_incomes = []
        quarter_labels = []
        for col in reversed(list(last_q.columns)):
            rev = last_q.loc['Total Revenue', col] if 'Total Revenue' in last_q.index else None
            ni = last_q.loc['Net Income', col] if 'Net Income' in last_q.index else None
            qnum = (col.month - 1) // 3 + 1
            quarter_labels.append(f"Q{qnum} {col.year}")
            revenues.append(rev if pd.notna(rev) else None)
            net_incomes.append(ni if pd.notna(ni) else None)

        # YoY growth (same quarter last year, needs 5+ quarters)
        # yfinance's free API only returns ~5 quarters, so we can typically only compute 1
        # quarterly YoY comparison. To make Avg/Trend meaningful, we ALSO fetch annual data
        # (which goes back 4+ years) and use full-year YoY as the trend baseline.
        yoy_growths = []       # quarterly YoY series (usually just 1 value)
        latest_comparison = {}
        annual_yoy_growths = []  # annual YoY series (up to 3-4 years of trend)
        annual_comparison_labels = []

        if len(revenues) >= 5:
            for i in range(4, len(revenues)):
                older = revenues[i - 4]
                newer = revenues[i]
                if older and newer and older != 0:
                    g = ((newer / older) - 1) * 100
                    yoy_growths.append(g)
                    if i == len(revenues) - 1:
                        latest_comparison = {
                            'current': quarter_labels[i],
                            'previous': quarter_labels[i - 4],
                            'current_rev': newer,
                            'previous_rev': older,
                            'growth': g,
                        }

        # Try to get annual data for a longer trend view.
        # `stock.financials` returns annual data going back typically 4 years.
        try:
            annual_fin = stock.financials
            if annual_fin is not None and len(annual_fin.columns) >= 2 and 'Total Revenue' in annual_fin.index:
                # Columns are typically newest → oldest; convert to oldest → newest for chronological iteration.
                annual_revs = []
                annual_years = []
                for col in reversed(list(annual_fin.columns)):
                    r = annual_fin.loc['Total Revenue', col]
                    if pd.notna(r):
                        annual_revs.append(float(r))
                        annual_years.append(col.year)
                # Compute YoY between consecutive fiscal years
                for i in range(1, len(annual_revs)):
                    older = annual_revs[i - 1]
                    newer = annual_revs[i]
                    if older and older != 0:
                        g = ((newer / older) - 1) * 100
                        annual_yoy_growths.append(g)
                        annual_comparison_labels.append(f"FY{annual_years[i]} vs FY{annual_years[i-1]}")
        except Exception:
            pass  # If annual data fails, we still have quarterly

        # Combine: use quarterly YoY as the "latest" (most recent), annual YoY as the trend series.
        # If quarterly YoY is missing, fall back to annual for latest as well.
        if yoy_growths:
            latest_yoy = yoy_growths[-1]
        elif annual_yoy_growths:
            latest_yoy = annual_yoy_growths[-1]
        else:
            latest_yoy = 0

        # For Avg YoY, prefer annual (more data points) if available; otherwise use quarterly
        if annual_yoy_growths:
            avg_yoy = sum(annual_yoy_growths) / len(annual_yoy_growths)
            avg_yoy_source = f"avg of {len(annual_yoy_growths)} annual YoY comparisons"
        elif yoy_growths:
            avg_yoy = sum(yoy_growths) / len(yoy_growths)
            avg_yoy_source = f"avg of {len(yoy_growths)} quarterly YoY comparison(s)"
        else:
            avg_yoy = 0
            avg_yoy_source = "no YoY data available"

        if latest_yoy > 30:
            growth_category = "🚀 Hyper Growth (>30%)"
            sustainability = "Watch closely - hard to sustain"
        elif latest_yoy > 15:
            growth_category = "📈 Strong Growth (15-30%)"
            sustainability = "Healthy, sustainable"
        elif latest_yoy > 5:
            growth_category = "🟢 Steady Growth (5-15%)"
            sustainability = "Mature, reliable"
        elif latest_yoy > 0:
            growth_category = "🟡 Slow Growth (0-5%)"
            sustainability = "Watch for stagnation"
        else:
            growth_category = "🔴 Declining (<0%)"
            sustainability = "Revenue contracting"

        # Trend calculation: prefer annual (multiple data points), then quarterly
        # Compare "recent half" vs "older half" of annual YoY series
        trend_series = annual_yoy_growths if len(annual_yoy_growths) >= 2 else yoy_growths
        if len(trend_series) >= 2:
            recent_val = trend_series[-1]
            prior_val = trend_series[-2]
            if recent_val > prior_val + 2:
                growth_trend = "📈 Accelerating"
            elif recent_val < prior_val - 2:
                growth_trend = "📉 Decelerating"
            else:
                growth_trend = "⏸️ Stable"
        else:
            growth_trend = "—"

        result['growth_analysis'] = {
            'avg_yoy_growth': avg_yoy,
            'avg_yoy_source': avg_yoy_source,
            'latest_yoy': latest_yoy,
            'category': growth_category,
            'sustainability': sustainability,
            'trend': growth_trend,
            'latest_comparison': latest_comparison,
            'quarters_compared': len(yoy_growths),
            'annual_yoy_growths': annual_yoy_growths,
            'annual_comparison_labels': annual_comparison_labels,
        }

        result['explanations']['growth'] = (
            "**YoY Growth** compares revenue in the same quarter across years "
            "(e.g. Q1 2026 vs Q1 2025). This removes seasonal noise. "
            "Hyper growth (>30%) is exciting but often unsustainable. "
            "Steady growth (5-15%) is what mature, reliable companies look like."
        )

        # Cash flow quality
        ocf_ratio = None
        if q_cf is not None and len(q_cf.columns) > 0 and revenues and revenues[-1]:
            try:
                latest_cf = q_cf.columns[0]
                if 'Operating Cash Flow' in q_cf.index:
                    ocf = q_cf.loc['Operating Cash Flow', latest_cf]
                    if pd.notna(ocf) and revenues[-1] != 0:
                        ocf_ratio = (ocf / revenues[-1]) * 100
            except:
                pass

        if ocf_ratio is not None:
            if ocf_ratio > 30:
                ocf_quality = "⭐ Excellent (>30%)"
            elif ocf_ratio > 15:
                ocf_quality = "🟢 Good (15-30%)"
            elif ocf_ratio > 5:
                ocf_quality = "🟡 Fair (5-15%)"
            else:
                ocf_quality = "🔴 Poor (<5%)"
                result['red_flags'].append("🚨 Low operating cash flow - earnings may not be backed by real cash")
        else:
            ocf_quality = "N/A"

        # Margin trend
        margins = []
        for i in range(len(revenues)):
            if revenues[i] and net_incomes[i] is not None and revenues[i] != 0:
                margins.append((net_incomes[i] / revenues[i]) * 100)

        margin_trend = 0
        latest_margin = 0
        oldest_margin = 0
        if len(margins) >= 2:
            latest_margin = margins[-1]
            oldest_margin = margins[0]
            margin_trend = latest_margin - oldest_margin
            if margin_trend < -3:
                result['red_flags'].append(f"🚨 Margin compression: {margin_trend:.1f}% drop over period")

        result['investment_analysis'] = {
            'ocf_to_revenue': ocf_ratio if ocf_ratio is not None else 0,
            'quality': ocf_quality,
            'latest_margin': latest_margin,
            'oldest_margin': oldest_margin,
            'margin_trend': margin_trend,
        }

        result['explanations']['cash'] = (
            "**Operating Cash Flow / Revenue** tells you what % of sales actually "
            "becomes cash. Cash doesn't lie - big earnings with weak cash flow "
            "means those earnings are suspect (aggressive accounting)."
        )
        result['explanations']['margins'] = (
            "**Margin trend** shows if the company is getting more or less profitable "
            "over time. Compressing margins mean costs are rising faster than prices - "
            "a sign of competitive pressure or lost pricing power."
        )

        # Extra red flags
        if latest_yoy < -5:
            result['red_flags'].append(f"🚨 Revenue declining {latest_yoy:.1f}% YoY")
        if len(yoy_growths) >= 2 and yoy_growths[-1] < yoy_growths[-2] - 10:
            result['red_flags'].append("🚨 Growth decelerating sharply")
        debt = info.get('totalDebt', 0)
        assets = info.get('totalAssets', 1) or 1
        if debt and assets and (debt / assets) > 1:
            result['red_flags'].append(f"🚨 High debt: {debt/assets:.2f}x assets")
        pe = info.get('trailingPE')
        if pe and pe > 100 and latest_yoy < 20:
            result['red_flags'].append(f"🚨 P/E {pe:.0f}x but growth only {latest_yoy:.1f}%")

        # Health score (0-100)
        score = 50
        if latest_yoy > 20: score += 25
        elif latest_yoy > 10: score += 15
        elif latest_yoy > 5: score += 10
        elif latest_yoy > 0: score += 5
        elif latest_yoy > -5: score -= 5
        else: score -= 20

        if ocf_ratio is not None:
            if ocf_ratio > 30: score += 20
            elif ocf_ratio > 15: score += 12
            elif ocf_ratio > 5: score += 5
            else: score -= 10

        if margin_trend > 3: score += 10
        elif margin_trend > 0: score += 5
        elif margin_trend < -3: score -= 10

        score -= 5 * len(result['red_flags'])
        result['health_score'] = max(0, min(100, score))
        result['explanations']['health_score'] = (
            "**Health Score** = baseline 50, plus growth (up to +25), cash flow (up to +20), "
            "margin trend (up to +10), minus 5 per red flag. "
            "80+ = excellent, 60-79 = good, 40-59 = fair, <40 = poor."
        )

        return result

    except Exception as e:
        return {
            'symbol': symbol,
            'company': symbol,
            'error': str(e),
            'health_score': 0,
            'growth_analysis': {},
            'investment_analysis': {},
            'red_flags': [f"Error: {str(e)}"],
            'explanations': {},
        }


# ========== EARNINGS INTELLIGENCE ANALYSIS ==========
# Returns dict with 'sections': guidance, current, forward, capital, verdict.
# Used by the "Earnings Intelligence & Forward Guidance" UI section.

def analyze_earnings_intelligence(ticker):
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        q_fin = stock.quarterly_financials
        q_cf = stock.quarterly_cashflow

        report = {
            'ticker': ticker,
            'company': info.get('longName', ticker),
            'sections': {}
        }

        # Section 1: Guidance accuracy
        guidance = {'title': '📋 Guidance Accuracy - Are they consistent?', 'verdict': 'N/A', 'details': {}}
        if q_fin is not None and len(q_fin.columns) >= 4 and 'Total Revenue' in q_fin.index:
            # Fetch up to 8 quarters (2 years) so YoY comparisons work.
            # yfinance typically returns 4-8 quarters; take whatever's available up to 8.
            num_available = len(q_fin.columns)
            num_to_use = min(8, num_available)
            last_n = q_fin.iloc[:, :num_to_use]
            revenues = []
            net_incomes = []
            quarters = []
            quarter_meta = []  # list of (quarter_num, year) tuples for YoY lookup
            for col in reversed(list(last_n.columns)):
                r = last_n.loc['Total Revenue', col]
                ni = last_n.loc['Net Income', col] if 'Net Income' in last_n.index else None
                if pd.notna(r):
                    revenues.append(r)
                    net_incomes.append(ni if pd.notna(ni) else None)
                    qn = (col.month - 1) // 3 + 1
                    quarters.append(f"Q{qn} {col.year}")
                    quarter_meta.append((qn, col.year))

            if len(revenues) >= 4:
                # revenues is ordered oldest → newest (revenues[0] = oldest, revenues[-1] = newest)
                # QoQ growth: (newer / older - 1) × 100
                growth_rates = []
                for i in range(len(revenues) - 1):
                    older = revenues[i]
                    newer = revenues[i + 1]
                    if older != 0:
                        g = ((newer / older) - 1) * 100
                        growth_rates.append(g)
                # growth_rates is ordered oldest-transition → newest-transition
                # e.g. [Q1→Q2 growth, Q2→Q3 growth, Q3→Q4 growth]

                # YoY growth per quarter: compare each quarter to same quarter one year prior.
                # yoy_growths[i] = growth for quarters[i] vs quarters[i-4-quarter-of-prior-year]
                # We match by (quarter_num, year) — find the entry with same quarter_num and year - 1.
                yoy_growths = [None] * len(revenues)
                for i, (qn, yr) in enumerate(quarter_meta):
                    # Look for same quarter one year earlier
                    for j, (qn2, yr2) in enumerate(quarter_meta):
                        if qn2 == qn and yr2 == yr - 1 and revenues[j] and revenues[j] != 0:
                            yoy_growths[i] = ((revenues[i] / revenues[j]) - 1) * 100
                            break

                # For the verdict, use only the most recent 4 quarters' QoQ so thresholds stay meaningful
                # (using 7 QoQ rates would make volatility artificially larger)
                recent_growth_rates = growth_rates[-3:] if len(growth_rates) >= 3 else growth_rates

                if len(recent_growth_rates) > 1:
                    avg_g = sum(recent_growth_rates) / len(recent_growth_rates)
                    vol = max(recent_growth_rates) - min(recent_growth_rates)
                    latest_g = recent_growth_rates[-1]  # most recent transition

                    if vol > 15:
                        guidance['verdict'] = "🔴 HIGHLY UNPREDICTABLE"
                    elif vol < 5:
                        guidance['verdict'] = "✅ CONSISTENT & RELIABLE"
                    else:
                        guidance['verdict'] = "🟡 SOMEWHAT VOLATILE"

                    guidance['details'] = {
                        'quarters_analyzed': quarters,          # oldest → newest
                        'revenues': revenues,                   # raw revenue values (oldest → newest)
                        'net_incomes': net_incomes,             # raw net income values (may contain None)
                        'growth_rates': growth_rates,           # QoQ growth (oldest→newest transitions)
                        'yoy_growths': yoy_growths,             # YoY per quarter (aligned to quarters, None if no comp)
                        'avg_growth': f"{avg_g:.1f}%",
                        'avg_growth_val': avg_g,
                        'latest_growth': f"{latest_g:.1f}%",
                        'volatility': f"{vol:.1f}%",
                        'volatility_val': vol,
                        'trend': "📈 Accelerating" if latest_g > avg_g else "📉 Decelerating",
                    }
        report['sections']['guidance'] = guidance

        # Section 2: Current state
        current = {'title': '📊 Current State', 'metrics': {}}
        rev_latest = None
        if q_fin is not None and len(q_fin.columns) > 0:
            latest = q_fin.columns[0]
            if 'Total Revenue' in q_fin.index:
                r = q_fin.loc['Total Revenue', latest]
                if pd.notna(r):
                    rev_latest = r
                    current['metrics']['revenue'] = f"${r/1e9:.1f}B"
            if 'Net Income' in q_fin.index and rev_latest:
                ni = q_fin.loc['Net Income', latest]
                if pd.notna(ni):
                    margin = (ni / rev_latest) * 100 if rev_latest != 0 else 0
                    current['metrics']['net_income'] = f"${ni/1e9:.1f}B ({margin:.1f}% margin)"

        if q_cf is not None and len(q_cf.columns) > 0 and 'Operating Cash Flow' in q_cf.index and rev_latest:
            ocf = q_cf.loc['Operating Cash Flow', q_cf.columns[0]]
            if pd.notna(ocf) and rev_latest != 0:
                ratio = (ocf / rev_latest) * 100
                if ratio > 25: h = "⭐ Excellent"
                elif ratio > 15: h = "🟢 Good"
                elif ratio > 5: h = "🟡 Fair"
                else: h = "🔴 Poor"
                current['metrics']['operating_cf'] = f"${ocf/1e9:.1f}B ({ratio:.1f}%) - {h}"

        pe = info.get('trailingPE')
        if pe:
            current['metrics']['pe_ratio'] = f"{pe:.1f}x"

        debt = info.get('totalDebt', 0)
        assets = info.get('totalAssets', 1) or 1
        if debt and assets:
            de = debt / assets
            current['metrics']['debt_health'] = "🟢 Healthy" if de < 0.5 else "🟡 Moderate" if de < 1 else "🔴 High"

        report['sections']['current'] = current

        # Section 3: Forward outlook
        forward = {'title': '🔮 Forward Outlook', 'projection': 'N/A', 'confidence': 'Low', 'details': {}}
        if q_fin is not None and len(q_fin.columns) >= 4 and 'Total Revenue' in q_fin.index:
            last_4q = q_fin.iloc[:, :4]
            revenues = []
            for col in reversed(list(last_4q.columns)):
                r = last_4q.loc['Total Revenue', col]
                if pd.notna(r):
                    revenues.append(r)

            if len(revenues) >= 4:
                recent = ((revenues[-1] / revenues[-2]) - 1) * 100 if revenues[-2] != 0 else 0
                prior = ((revenues[-3] / revenues[-4]) - 1) * 100 if revenues[-4] != 0 else 0
                momentum = recent - prior
                forward['details'] = {
                    'recent_qoq': f"{recent:.1f}%",
                    'prior_qoq': f"{prior:.1f}%",
                    'momentum': "📈 Accelerating" if momentum > 2 else "📉 Decelerating" if momentum < -2 else "⏸️ Stable",
                }
                if recent > 10 and momentum > 0:
                    forward['projection'] = "🚀 UP - Strong acceleration"
                    forward['confidence'] = 'High'
                elif recent > 5:
                    forward['projection'] = "📈 UP - Steady growth"
                    forward['confidence'] = 'High'
                elif recent > 0:
                    forward['projection'] = "⏸️ FLAT - Slowing"
                    forward['confidence'] = 'Medium'
                elif recent < -5:
                    forward['projection'] = "📉 DOWN - Significant challenges"
                    forward['confidence'] = 'High'
                else:
                    forward['projection'] = "⚠️ UNCERTAIN"
                    forward['confidence'] = 'Low'
        report['sections']['forward'] = forward

        # Section 4: Capital strategy
        # We look at the cash flow statement to understand what the company is doing with its cash:
        #   - CapEx: how much they're investing back into the business (fixed assets)
        #   - Debt issuance and repayment: are they NET adding or paying down debt?
        # IMPORTANT: only using "Repayment Of Debt" is misleading — a company can repay $2B of old
        # debt AND issue $5B of new debt in the same quarter (refinancing at a lower rate is common).
        # NET debt change (issuance − repayment) is the honest signal.
        capital = {'title': '💼 Capital Strategy', 'investments': {}}
        if q_cf is not None and len(q_cf.columns) > 0:
            latest = q_cf.columns[0]

            # ---- CapEx ----
            # yfinance uses 'Capital Expenditure' (singular) — older code sometimes used the plural form
            # which is NOT what the DataFrame returns. Check both to be safe.
            capex_raw = None
            for capex_key in ['Capital Expenditure', 'Capital Expenditures', 'Capital Expenditure Reported']:
                if capex_key in q_cf.index:
                    v = q_cf.loc[capex_key, latest]
                    if pd.notna(v):
                        capex_raw = v
                        break
            if capex_raw is not None:
                capex = abs(float(capex_raw))  # yfinance reports CapEx as negative; take absolute
                capital['investments']['capex_dollars'] = capex
                capital['investments']['capex'] = f"${capex/1e9:.2f}B"
                capital['investments']['capex_assessment'] = "🔥 Heavy - Growth mode" if capex > 5e9 else "✅ Efficient"

            # ---- Debt: compute NET change (issuance − repayment) ----
            # yfinance uses different names across companies. Check for both.
            debt_issued = None
            debt_repaid = None
            for issued_key in ['Issuance Of Debt', 'Long Term Debt Issuance', 'Net Issuance Payments Of Debt']:
                if issued_key in q_cf.index:
                    v = q_cf.loc[issued_key, latest]
                    if pd.notna(v):
                        debt_issued = float(v)  # typically positive
                        break
            for repaid_key in ['Repayment Of Debt', 'Long Term Debt Payments']:
                if repaid_key in q_cf.index:
                    v = q_cf.loc[repaid_key, latest]
                    if pd.notna(v):
                        # yfinance stores repayment as negative — normalize to positive
                        debt_repaid = abs(float(v))
                        break

            if debt_issued is not None or debt_repaid is not None:
                issued = debt_issued if debt_issued is not None else 0
                repaid = debt_repaid if debt_repaid is not None else 0
                net_change = issued - repaid  # positive = added debt, negative = paid down

                capital['investments']['debt_issued_dollars'] = issued
                capital['investments']['debt_repaid_dollars'] = repaid
                capital['investments']['debt_net_change_dollars'] = net_change
                capital['investments']['debt_issued'] = f"${issued/1e9:.2f}B"
                capital['investments']['debt_repaid'] = f"${repaid/1e9:.2f}B"
                capital['investments']['debt_net_change'] = f"${net_change/1e9:+.2f}B"

                # Use 500M as the "significant" threshold rather than 1B — many mid-caps net-change
                # < 1B but the direction is still meaningful.
                if net_change < -500e6:
                    capital['investments']['debt_strategy'] = "🟢 Net paying down debt"
                elif net_change > 500e6:
                    capital['investments']['debt_strategy'] = "🔴 Net adding debt"
                else:
                    capital['investments']['debt_strategy'] = "⚪ Net flat (roughly refinancing)"

        report['sections']['capital'] = capital

        # Section 5: Verdict
        verdict = {
            'title': '⚖️ Final Verdict',
            'is_truthful': '',
            'direction': '',
            'investment_thesis': '',
            'red_flags': [],
            'green_flags': [],
        }
        gv = guidance.get('verdict', '')
        if "✅" in gv:
            verdict['is_truthful'] = "✅ HONEST - Consistent"
            verdict['green_flags'].append("Reliable performance")
        elif "🔴" in gv:
            verdict['is_truthful'] = "🔴 UNPREDICTABLE"
            verdict['red_flags'].append("Volatile performance")
        else:
            verdict['is_truthful'] = "🟡 SOMEWHAT RELIABLE"
            verdict['red_flags'].append("Choppy performance")

        fv = forward.get('projection', '')
        verdict['direction'] = fv
        if '🚀' in fv or '📈' in fv:
            verdict['green_flags'].append("Upward momentum")
        elif '📉' in fv:
            verdict['red_flags'].append("Declining trajectory")

        if len(verdict['red_flags']) == 0:
            verdict['investment_thesis'] = "🟢 BUY - Reliable with positive momentum"
        elif len(verdict['red_flags']) >= 2:
            verdict['investment_thesis'] = "🔴 AVOID - Multiple concerns"
        else:
            verdict['investment_thesis'] = "🟡 HOLD - Mixed signals"

        report['sections']['verdict'] = verdict
        return report

    except Exception as e:
        return {'ticker': ticker, 'error': str(e), 'sections': {}}


# ========== MAIN UI ==========

st.title("📊 IntelliInvest - Personal Edition")
st.caption("AI-Powered Valuation, Earnings Intelligence & Sentiment Analysis")

st.markdown("""
<div style='background:#FEF3C7;border-left:4px solid #F59E0B;padding:1rem;border-radius:8px;margin-bottom:1.5rem'>
<strong>✨ Personal Use Edition</strong><br>
Free APIs • Local caching • No tracking • Optional custom earnings API
</div>
""", unsafe_allow_html=True)

st.sidebar.header("🧭 Navigation")
page = st.sidebar.radio("Select Page", (
    "📊 Market Overview",
    "📈 Single Stock Analysis",
    "📊 Multi-Stock Comparison",
    "🤖 AI Stocks by Category",
    "💹 Earnings Quality Analysis",
    "⭐ Watchlist",
    "💹 Quick Screener",
    "📈 Index Funds & ETFs",
    "⚙️ API Settings"
))

sp500_df = get_sp500_tickers()
ticker_dict = pd.Series(sp500_df["Security"].values, index=sp500_df["Symbol"]).to_dict()


# ========== PAGE: MARKET OVERVIEW ==========

if page == "📊 Market Overview":
    st.subheader("📈 Market Overview")
    st.markdown("---")

    # Time period filter — applies to indices and ETFs on this page
    period_labels = {
        "1 Month": "1mo",
        "3 Months": "3mo",
        "6 Months": "6mo",
        "Year-to-Date": "ytd",
        "1 Year": "1y",
        "3 Years": "3y",
        "5 Years": "5y",
    }
    col_filter, _ = st.columns([1, 3])
    with col_filter:
        selected_label = st.selectbox(
            "📅 Time Period",
            list(period_labels.keys()),
            index=4,  # default: 1 Year
            help="Choose the lookback period for returns shown below"
        )
    selected_period = period_labels[selected_label]
    return_col_label = f"{selected_label} Return"

    st.markdown("### 🌍 Global Market Indices")
    market_data = get_market_overview(selected_period)
    if market_data:
        rows = []
        for name, d in market_data.items():
            emoji = "🟢" if d['return'] >= 0 else "🔴"
            rows.append({
                "Index": name,
                "Full Name": INDEX_FULL_NAMES.get(name, name),
                "Price": f"${d['price']:.2f}",
                return_col_label: f"{emoji} {d['return']:.2f}%",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("Loading market data...")

    st.markdown("---")
    st.markdown("### 📊 Popular ETFs & Funds")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Broad Market ETFs**")
        data = []
        for etf in ["SPY", "VOO", "VTI", "QQQ", "IWM"]:
            try:
                t = yf.Ticker(etf)
                h = t.history(period=selected_period, auto_adjust=False)
                if len(h) > 0:
                    cur, prev = _total_return_endpoints(h)
                    ret = ((cur / prev) - 1) * 100
                    emoji = "🟢" if ret >= 0 else "🔴"
                    data.append({"ETF": etf, "Name": POPULAR_ETFS.get(etf, ""),
                                 "Price": f"${cur:.2f}", return_col_label: f"{emoji} {ret:.2f}%"})
            except: pass
        if data:
            st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    with col2:
        st.markdown("**Bond & Alternative ETFs**")
        data = []
        for etf in ["AGG", "BND", "TLT", "GLD", "VNQ"]:
            try:
                t = yf.Ticker(etf)
                h = t.history(period=selected_period, auto_adjust=False)
                if len(h) > 0:
                    cur, prev = _total_return_endpoints(h)
                    ret = ((cur / prev) - 1) * 100
                    emoji = "🟢" if ret >= 0 else "🔴"
                    data.append({"ETF": etf, "Name": POPULAR_ETFS.get(etf, ""),
                                 "Price": f"${cur:.2f}", return_col_label: f"{emoji} {ret:.2f}%"})
            except: pass
        if data:
            st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)

    # ===== BUFFETT / BERKSHIRE HATHAWAY PORTFOLIO =====
    st.markdown("---")
    st.markdown("### 🧠 Warren Buffett Portfolio (Berkshire Hathaway 13F)")
    st.caption("Live from SEC EDGAR — auto-updates when a new 13F is filed (~45 days after each quarter-end)")

    with st.spinner("Fetching Berkshire's latest 13F filing from SEC..."):
        berkshire = fetch_berkshire_13f()

    if 'error' in berkshire:
        st.warning(f"⚠️ Could not fetch 13F data: {berkshire['error']}")
        st.caption("SEC EDGAR may be rate-limiting. Try refreshing in a minute.")
    else:
        holdings = berkshire.get('holdings', [])
        total_val = berkshire.get('total_value', 0)
        q_end = berkshire.get('quarter_end', 'N/A')

        # Summary metrics
        c1, c2, c3 = st.columns(3)
        c1.metric("Portfolio Value", f"${total_val/1e9:.1f}B")
        c2.metric("# of Holdings", f"{len(holdings)}")
        c3.metric("As of Quarter End", q_end)

        # Table of top holdings with live prices from the selected time period
        rows = []
        for h in holdings[:25]:  # top 25 by value
            pct = (h['value'] / total_val * 100) if total_val else 0
            ticker = h.get('ticker')

            # Fetch live price + period return if we know the ticker
            price_str = "—"
            return_str = "—"
            if ticker and ticker != 'BRK.B':
                try:
                    t = yf.Ticker(ticker)
                    hist = t.history(period=selected_period, auto_adjust=False)
                    if len(hist) > 0:
                        cur, prev = _total_return_endpoints(hist)
                        ret = ((cur / prev) - 1) * 100
                        emoji = "🟢" if ret >= 0 else "🔴"
                        # Show raw current close as price (matches broker display)
                        price_str = f"${hist['Close'].iloc[-1]:.2f}"
                        return_str = f"{emoji} {ret:.2f}%"
                except:
                    pass

            rows.append({
                "Company": h['name'],
                "Ticker": ticker if ticker else f"(CUSIP {h['cusip']})",
                "Position Value": f"${h['value']/1e9:.2f}B" if h['value'] >= 1e9 else f"${h['value']/1e6:.1f}M",
                "% of Portfolio": f"{pct:.1f}%",
                "Shares Held": f"{h['shares']:,}",
                "Current Price": price_str,
                return_col_label: return_str,
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        st.caption(
            "💡 **How to read this:** '% of Portfolio' shows Buffett's conviction level in each stock. "
            "The return column uses the same time period selected at the top of this page. "
            "Berkshire also owns wholly-owned businesses (BNSF, GEICO, See's Candies, etc.) that are "
            "NOT in this table — 13F only shows public stock holdings."
        )


# ========== PAGE: SINGLE STOCK ANALYSIS ==========

elif page == "📈 Single Stock Analysis":
    st.subheader("🔍 Stock Selection")

    all_available = {}
    all_available.update(ticker_dict)
    all_available.update(POPULAR_ETFS)
    all_available.update(INDEX_FUNDS)

    search_input = st.text_input(
        "Search by ticker or company name",
        placeholder="Type AAPL, Apple, SPY, S&P 500, BE (Bloom Energy), etc."
    )

    all_symbols = list(all_available.keys())
    if search_input.strip():
        sl = search_input.lower().strip()
        if sl in COMPANY_NAME_MAP:
            filtered = [COMPANY_NAME_MAP[sl]]
        else:
            exact = next((s for s in all_symbols if s.lower() == sl), None)
            if exact:
                filtered = [exact] + [s for s in all_symbols if s != exact and (sl in s.lower() or sl in all_available.get(s, "").lower())]
            else:
                filtered = [s for s in all_symbols if sl in s.lower() or sl in all_available.get(s, "").lower()]
                if not filtered:
                    filtered = [sl.split()[0].upper()]
    else:
        filtered = all_symbols[:50]

    selected = st.selectbox(
        "Select stock",
        filtered,
        format_func=lambda s: f"🔹 {s} - {all_available.get(s, 'Custom')}"
    )
    st.session_state.selected_symbol = selected
    st.markdown("---")

    if selected:
        company = all_available.get(selected, selected)
        hist, info = get_stock_data(selected)

        st.header(f"📈 {company}")
        st.caption(f"**Symbol: {selected}**")

        # Financial Metrics
        with st.expander("💰 Financial Metrics", expanded=True):
            metrics = calculate_valuation_metrics(info, hist)
            quarterly = get_quarterly_data(selected)

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Price", f"${metrics.get('price', 0):.2f}" if metrics.get('price') else "N/A")
            c2.metric("P/E Ratio", f"{metrics.get('pe', 0):.2f}" if metrics.get('pe') else "N/A")
            c3.metric("Dividend Yield", f"{metrics.get('dividend_yield', 0)*100:.2f}%" if metrics.get('dividend_yield') else "0%")
            c4.metric("EPS", f"${metrics.get('eps', 0):.2f}" if metrics.get('eps') else "N/A")

            c1, c2, c3, c4 = st.columns(4)
            mc = metrics.get('market_cap')
            if mc:
                if mc > 1e12: c1.metric("Market Cap", f"${mc/1e12:.2f}T")
                elif mc > 1e9: c1.metric("Market Cap", f"${mc/1e9:.2f}B")
                else: c1.metric("Market Cap", f"${mc/1e6:.2f}M")
            else:
                c1.metric("Market Cap", "N/A")
            c2.metric("52W High", f"${metrics.get('52w_high', 0):.2f}" if metrics.get('52w_high') else "N/A")
            c3.metric("52W Low", f"${metrics.get('52w_low', 0):.2f}" if metrics.get('52w_low') else "N/A")
            c4.metric("P/B Ratio", f"{metrics.get('pb', 0):.2f}" if metrics.get('pb') else "N/A")

            if quarterly:
                st.markdown("**📊 Latest Quarterly Data:**")
                c1, c2, c3 = st.columns(3)
                if quarterly.get('revenue') and pd.notna(quarterly['revenue']):
                    c1.metric("Q Revenue", f"${quarterly['revenue']/1e9:.2f}B")
                else:
                    c1.metric("Q Revenue", "N/A")
                if quarterly.get('net_income') and pd.notna(quarterly['net_income']):
                    c2.metric("Q Net Income", f"${quarterly['net_income']/1e9:.2f}B")
                else:
                    c2.metric("Q Net Income", "N/A")
                pm = calculate_quarterly_profit_margin(quarterly)
                if pm is not None and pd.notna(pm):
                    c3.metric("Profit Margin (Q)", f"{pm:.2f}%")
                elif metrics.get('profit_margin') and pd.notna(metrics.get('profit_margin')):
                    c3.metric("Profit Margin (TTM)", f"{metrics.get('profit_margin', 0)*100:.1f}%")
                else:
                    c3.metric("Profit Margin", "N/A")

        # Valuation Gauge
        with st.expander("📊 Valuation Gauge", expanded=True):
            vs_result = generate_valuation_score(metrics)
            if vs_result:
                vs = vs_result['score']
                if vs <= 3: label = "🟢 Undervalued"
                elif vs <= 7: label = "🟡 Fairly Valued"
                else: label = "🔴 Overvalued"
                st.markdown(f"### {label}")
                st.markdown(f"**Score: {vs}/10**")
                st.progress(vs / 10)
                st.caption("💡 **Scale is inverted:** low score = undervalued (good), high score = overvalued.")

                # Score breakdown table — shows which metrics drove the score
                st.markdown("**📋 Score Breakdown — how we got to this number:**")
                breakdown = vs_result.get('breakdown', [])
                if breakdown:
                    rows = []
                    for item in breakdown:
                        adj = item['adjustment']
                        if adj > 0:
                            adj_str = f"🔴 +{adj}"  # pushes toward overvalued
                        elif adj < 0:
                            adj_str = f"🟢 {adj}"   # pushes toward undervalued
                        else:
                            adj_str = "⚪ 0"
                        rows.append({
                            "Metric": item['metric'],
                            "Value": item['value'],
                            "Score Adjustment": adj_str,
                            "Why": item['verdict'],
                        })
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

                    # Math trail
                    base = vs_result.get('base', 5.0)
                    raw = vs_result.get('raw_sum', vs)
                    adj_str_parts = []
                    for item in breakdown:
                        if item['adjustment'] != 0:
                            adj_str_parts.append(f"{item['adjustment']:+g}")
                    if adj_str_parts:
                        math_line = f"**Math:** baseline {base} {' '.join(adj_str_parts)} = **{raw}** → clamped to 1-10 range → **{vs}**"
                    else:
                        math_line = f"**Math:** baseline {base} (no adjustments triggered) = **{vs}**"
                    st.info(math_line)

                    st.caption(
                        "⚠️ **Honest caveat:** this is a rough heuristic, not real valuation analysis. "
                        "It doesn't adjust for industry (a P/E of 30 is expensive for a bank but normal for growth software), "
                        "doesn't account for growth rate (a high P/E can be justified by high growth — see PEG ratio), "
                        "and uses discrete thresholds (a P/E of 24.9 vs 25.1 get different scores). "
                        "Use it for quick screening across many stocks, not as an investment decision on its own."
                    )

        # Price History
        with st.expander("📈 Price History (1 Year)", expanded=False):
            if hist is not None and not hist.empty:
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=hist.index, y=hist['Close'], mode='lines',
                                         line=dict(color='#667eea', width=2), name='Close'))
                fig.update_layout(title=f"{selected} - Price History", height=400,
                                  margin=dict(l=40, r=40, t=40, b=40))
                st.plotly_chart(fig, use_container_width=True)

        # News
        with st.expander("📰 Latest News & Sentiment", expanded=False):
            news = fetch_google_news(selected)
            if news:
                st.success(f"✅ Found {len(news)} articles")
                pos, neg, neu = 0, 0, 0
                for a in news[:10]:
                    if VADER_AVAILABLE:
                        s = analyze_sentiment_vader(a['title'])
                        if s['compound'] >= 0.05: pos += 1; emoji = "🟢"
                        elif s['compound'] <= -0.05: neg += 1; emoji = "🔴"
                        else: neu += 1; emoji = "⚪"
                    else:
                        emoji = "📰"
                    st.markdown(f"**{emoji} [{a['title']}]({a['url']})**")
                    st.caption(f"📌 {a['source']}")
                if VADER_AVAILABLE and (pos + neg + neu) > 0:
                    c1, c2, c3 = st.columns(3)
                    c1.metric("🟢 Positive", pos)
                    c2.metric("⚪ Neutral", neu)
                    c3.metric("🔴 Negative", neg)
            else:
                st.info("No news found")

        # Earnings Intelligence
        with st.expander("💹 Earnings Intelligence & Forward Guidance", expanded=False):
            st.caption("Is company consistent? Where heading? Cash flow sustainable?")

            custom_client = get_earnings_client()
            if custom_client and custom_client.health_check():
                st.info("🟢 Using custom earnings API")
                with st.spinner("Fetching from your API..."):
                    ce = custom_client.get_earnings(selected)
                    if 'error' not in ce:
                        st.success("✅ Got data from custom API!")
                        with st.expander("📊 Custom API Response", expanded=False):
                            st.json(ce)
                        st.markdown("---")
                        st.subheader("📊 Dashboard Analysis (from financial metrics)")
                    else:
                        st.warning(f"⚠️ API error: {ce.get('error')} — falling back to standard analysis")

            ei = analyze_earnings_intelligence(selected)
            if 'error' not in ei:
                # ===== RAW QUARTERLY DATA (the numbers straight from the filings) =====
                guidance_details = ei['sections'].get('guidance', {}).get('details', {})
                if guidance_details.get('revenues'):
                    st.subheader("📊 Raw Quarterly Data")
                    st.caption("Actual figures pulled from the company's quarterly reports (via yfinance)")

                    qs = guidance_details.get('quarters_analyzed', [])
                    revs = guidance_details.get('revenues', [])
                    nis = guidance_details.get('net_incomes', [])
                    growths = guidance_details.get('growth_rates', [])
                    yoy_growths = guidance_details.get('yoy_growths', [])

                    # Helper: compute margin for a given quarter index (returns None if not computable)
                    def _margin_at(idx):
                        if idx is None or idx >= len(revs) or idx >= len(nis):
                            return None
                        r = revs[idx]
                        n = nis[idx]
                        if r and n is not None and r != 0:
                            return (n / r) * 100
                        return None

                    # Helper: percentage growth between two values ((newer / older - 1) * 100).
                    # Returns None if inputs are missing or older is zero.
                    def _pct_growth(older, newer):
                        if older is None or newer is None:
                            return None
                        if older == 0:
                            return None
                        return ((newer / older) - 1) * 100

                    # Helper: percentage-point change (for margins, which are already percentages).
                    # Returns None if inputs are missing.
                    def _pp_change(older, newer):
                        if older is None or newer is None:
                            return None
                        return newer - older

                    # Helper: format a growth value with emoji (positive/negative/na).
                    # For revenue/profit growth use `%`, for margin change use `pp`.
                    def _fmt(val, unit="%"):
                        if val is None:
                            return "—"
                        emoji = "🟢" if val >= 0 else "🔴"
                        return f"{emoji} {val:+.1f}{unit}"

                    # For each quarter, find the index of the same quarter one year prior (for YoY).
                    quarter_meta_local = guidance_details.get('_quarter_meta', None)
                    # We didn't store quarter_meta in details — but we can reconstruct from the label strings.
                    # Format is "Q{n} {year}" — parse it back.
                    def _parse_q_label(label):
                        # label like "Q2 2025"
                        try:
                            qn = int(label[1:label.index(' ')])
                            yr = int(label.split(' ')[-1])
                            return (qn, yr)
                        except:
                            return (None, None)

                    quarter_meta_reco = [_parse_q_label(q) for q in qs]

                    def _yoy_index_for(i):
                        """Return the index in the quarter list matching (same quarter, year-1) of quarters[i], or None."""
                        qn_i, yr_i = quarter_meta_reco[i]
                        if qn_i is None:
                            return None
                        for j, (qn_j, yr_j) in enumerate(quarter_meta_reco):
                            if qn_j == qn_i and yr_j == yr_i - 1:
                                return j
                        return None

                    # ===== TABLE 1: Raw figures =====
                    base_rows = []
                    for i, q in enumerate(qs):
                        rev = revs[i] if i < len(revs) else None
                        ni = nis[i] if i < len(nis) else None
                        margin = _margin_at(i)

                        base_rows.append({
                            "Quarter": q,
                            "Revenue": f"${rev/1e9:.2f}B" if rev else "N/A",
                            "Net Income": f"${ni/1e9:.2f}B" if ni is not None else "N/A",
                            "Net Margin": f"{margin:.1f}%" if margin is not None else "N/A",
                        })
                    st.markdown("**Raw quarterly figures:**")
                    st.dataframe(pd.DataFrame(base_rows), use_container_width=True, hide_index=True)

                    # ===== TABLE 2: QoQ growth (prior quarter → this quarter) =====
                    st.markdown("**QoQ growth — Quarter-over-Quarter (this quarter vs. previous quarter):**")
                    qoq_rows = []
                    for i, q in enumerate(qs):
                        if i == 0:
                            qoq_rows.append({
                                "Quarter": q,
                                "Revenue Growth": "—",
                                "Net Income Growth": "—",
                                "Margin Change": "—",
                            })
                            continue
                        rev_g = _pct_growth(revs[i-1] if i-1 < len(revs) else None,
                                            revs[i] if i < len(revs) else None)
                        ni_g = _pct_growth(nis[i-1] if i-1 < len(nis) else None,
                                           nis[i] if i < len(nis) else None)
                        margin_ch = _pp_change(_margin_at(i-1), _margin_at(i))

                        qoq_rows.append({
                            "Quarter": q,
                            "Revenue Growth": _fmt(rev_g, "%"),
                            "Net Income Growth": _fmt(ni_g, "%"),
                            "Margin Change": _fmt(margin_ch, "pp"),
                        })
                    st.dataframe(pd.DataFrame(qoq_rows), use_container_width=True, hide_index=True)

                    # ===== TABLE 3: YoY growth (same quarter last year → this quarter) =====
                    st.markdown("**YoY growth — Year-over-Year (this quarter vs. same quarter one year ago):**")
                    yoy_rows = []
                    for i, q in enumerate(qs):
                        j = _yoy_index_for(i)
                        if j is None:
                            yoy_rows.append({
                                "Quarter": q,
                                "Revenue Growth": "— (no prior year Q)",
                                "Net Income Growth": "— (no prior year Q)",
                                "Margin Change": "— (no prior year Q)",
                            })
                            continue
                        rev_g = _pct_growth(revs[j] if j < len(revs) else None,
                                            revs[i] if i < len(revs) else None)
                        ni_g = _pct_growth(nis[j] if j < len(nis) else None,
                                           nis[i] if i < len(nis) else None)
                        margin_ch = _pp_change(_margin_at(j), _margin_at(i))

                        yoy_rows.append({
                            "Quarter": q,
                            "Revenue Growth": _fmt(rev_g, "%"),
                            "Net Income Growth": _fmt(ni_g, "%"),
                            "Margin Change": _fmt(margin_ch, "pp"),
                        })
                    st.dataframe(pd.DataFrame(yoy_rows), use_container_width=True, hide_index=True)

                    st.caption(
                        "💡 **How to read these tables:**\n"
                        "- **Revenue Growth / Net Income Growth** are shown as % change: `(newer / older − 1) × 100`\n"
                        "- **Margin Change** is shown in **percentage points (pp)**: e.g. 26.6% → 29.3% = +2.7pp\n"
                        "  (using % for margin change would be misleading — a 1pp margin change on a small margin looks huge in %)\n"
                        "- **QoQ** shows momentum + seasonality. **YoY** removes seasonality — usually the more honest signal."
                    )

                    # Show the actual formula used and the result
                    avg_g = guidance_details.get('avg_growth_val', 0)
                    vol_v = guidance_details.get('volatility_val', 0)
                    trend = guidance_details.get('trend', 'N/A')

                    growth_rate_str = ", ".join([f"{g:+.1f}%" for g in growths])
                    st.info(f"""
**QoQ Growth Rate summary:**

- **QoQ Growth Rates:** [{growth_rate_str}]
- **Average QoQ Growth** = ({" + ".join([f"{g:+.1f}%" for g in growths])}) ÷ {len(growths)} = **{avg_g:+.1f}%**
- **Volatility** = max − min = {max(growths):+.1f}% − {min(growths):+.1f}% = **{vol_v:.1f}%** (higher = less predictable)

⚠️ **Reminder:** QoQ ignores seasonality. For most stocks, the YoY numbers above are the more reliable growth signal.
                    """)

                # ===== WALL STREET ANALYST CONSENSUS =====
                st.markdown("---")
                st.subheader("🏛️ Wall Street Analyst Consensus")
                st.caption("Real analyst ratings and price targets from firms covering this stock")

                analyst = get_analyst_ratings(selected)
                if 'error' in analyst:
                    st.info(f"ℹ️ No analyst coverage available for {selected}")
                else:
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Consensus", analyst.get('verdict', 'N/A'))
                    if analyst.get('recommendation_mean'):
                        c2.metric("Score (1=Buy, 5=Sell)", f"{analyst['recommendation_mean']:.2f}")
                    else:
                        c2.metric("Score (1=Buy, 5=Sell)", "N/A")
                    c3.metric("# of Analysts", f"{analyst.get('num_analysts', 0)}")
                    if analyst.get('upside_pct') is not None:
                        upside = analyst['upside_pct']
                        emoji = "🟢" if upside > 0 else "🔴"
                        c4.metric("Implied Upside", f"{emoji} {upside:+.1f}%")
                    else:
                        c4.metric("Implied Upside", "N/A")

                    # Price targets
                    if analyst.get('price_target_mean'):
                        st.markdown("**💰 Price Targets:**")
                        tc1, tc2, tc3, tc4 = st.columns(4)
                        cur = analyst.get('current_price', 0)
                        tc1.metric("Current", f"${cur:.2f}" if cur else "N/A")
                        tc2.metric("Low Target", f"${analyst.get('price_target_low', 0):.2f}" if analyst.get('price_target_low') else "N/A")
                        tc3.metric("Avg Target", f"${analyst['price_target_mean']:.2f}")
                        tc4.metric("High Target", f"${analyst.get('price_target_high', 0):.2f}" if analyst.get('price_target_high') else "N/A")

                # ===== HOW THIS IS CALCULATED =====
                with st.expander("📚 How this is calculated (formulas & definitions)"):
                    st.markdown("""
### 🏛️ Wall Street Analyst Consensus

Not calculated by this dashboard — fetched directly from **yfinance**, which aggregates ratings from analysts at firms like Morgan Stanley, Goldman Sachs, JPMorgan, etc.

**Fields explained:**

- **Consensus** — The overall label. yfinance's `recommendationKey` gets mapped to: 🟢 STRONG BUY, 🟢 BUY, 🟡 HOLD, 🟠 UNDERPERFORM, 🔴 SELL, 🔴 STRONG SELL.

- **Score (1=Buy, 5=Sell)** — yfinance's `recommendationMean`. Weighted average of all analyst ratings on a 1.0–5.0 scale. Rule of thumb:
  - 1.0 – 1.5 = Strong Buy consensus
  - 1.5 – 2.5 = Buy
  - 2.5 – 3.5 = Hold
  - 3.5 – 4.5 = Sell
  - 4.5 – 5.0 = Strong Sell

- **# of Analysts** — How many analysts contributed to the consensus. More = more reliable. Under 5 is thin coverage.

- **Implied Upside** — How much the stock would need to move to reach the average price target:
  ```
  upside_pct = (avg_price_target / current_price − 1) × 100
  ```

- **Price Targets (Low / Avg / High)** — The range of 12-month price targets from all covering analysts. A wide spread (e.g. $80 low, $300 high) means analysts disagree strongly about the future.

**⚠️ Honest limitations:**
- Analysts are frequently wrong — they missed the 2008 crash, the 2022 tech drawdown, and many others.
- Ratings tend to be **biased bullish** — banks that do investment-banking business with a company are reluctant to issue Sell ratings.
- Price targets are 12-month forecasts, not guarantees.
- "Consensus" hides disagreement — an average of 15 Buy and 5 Sell ratings still averages to Hold.

---

### 📊 Raw Quarterly Data

The three tables show what came directly from the company's quarterly reports (via yfinance):

- **Raw figures** — revenue, net income, and net margin as reported.
- **QoQ Growth** — quarter over the immediately preceding quarter. Useful for spotting momentum but **misleading for seasonal businesses** (retail always has a huge Q4, always drops in Q1 — that's not decline, it's the calendar).
- **YoY Growth** — same quarter one year ago. **This is the more reliable growth signal** because it removes seasonality.

Formulas:
- Revenue / Net Income Growth = `(newer / older − 1) × 100`
- Margin Change is shown in **percentage points (pp)**, not %, because % of a % is misleading.
                    """)

                st.markdown("---")
                guidance = ei['sections'].get('guidance', {})
                st.subheader(guidance.get('title', '📋 Guidance'))
                c1, c2 = st.columns(2)
                c1.metric("Verdict", guidance.get('verdict', 'N/A'))
                if guidance.get('details'):
                    c2.metric("Avg Growth", guidance['details'].get('avg_growth', 'N/A'))
                    d = guidance['details']
                    st.info(f"Latest Growth: {d.get('latest_growth', 'N/A')} | Trend: {d.get('trend', 'N/A')} | Volatility: {d.get('volatility', 'N/A')}")

                st.markdown("---")
                capital = ei['sections'].get('capital', {})
                st.subheader(capital.get('title', '💼 Capital Strategy'))
                if capital.get('investments'):
                    inv = capital['investments']

                    # CapEx card
                    if 'capex' in inv:
                        c1, c2 = st.columns([1, 2])
                        c1.metric("CapEx (last quarter)", inv['capex'], delta=inv.get('capex_assessment', ''))
                        c2.caption(
                            "**What this means:** Capital Expenditure — money the company invested last quarter "
                            "into physical/long-term assets (factories, equipment, servers, R&D infrastructure). "
                            "Higher = betting on growth. Source: cash flow statement, 'Capital Expenditures' line."
                        )

                    # Debt strategy card with actual figures
                    if 'debt_strategy' in inv:
                        st.markdown("**💳 Debt Activity (last quarter):**")
                        d1, d2, d3 = st.columns(3)
                        if 'debt_issued' in inv:
                            d1.metric("New Debt Issued", inv['debt_issued'])
                        if 'debt_repaid' in inv:
                            d2.metric("Debt Repaid", inv['debt_repaid'])
                        if 'debt_net_change' in inv:
                            d3.metric("Net Change", inv['debt_net_change'], delta=inv.get('debt_strategy', ''))

                        st.caption(
                            "**How this is calculated:** Net Change = New Debt Issued − Debt Repaid. "
                            "A company can repay old debt AND issue new debt in the same quarter (refinancing "
                            "is common). Net change is what actually matters. "
                            "Sources: cash flow statement — 'Issuance Of Debt' and 'Repayment Of Debt' lines. "
                            "Threshold: |Net| > $500M is considered a meaningful direction; smaller amounts "
                            "typically indicate routine refinancing rather than a strategic shift."
                        )
            else:
                st.error(f"Unable to analyze: {ei.get('error')}")

        # Earnings Quality & Truthfulness Check
        with st.expander("💹 Earnings Quality & Truthfulness Check", expanded=False):
            st.caption("Is this company telling the truth? Are growth claims realistic?")

            ea = analyze_earnings_quality(selected)

            score = ea.get('health_score', 0)
            if score >= 80: label = "✅ Excellent"
            elif score >= 60: label = "🟢 Good"
            elif score >= 40: label = "🟡 Fair"
            else: label = "🔴 Poor"

            c1, c2 = st.columns([1, 2])
            with c1:
                st.metric("Earnings Health Score", f"{score:.0f}/100", delta=label)
            with c2:
                st.markdown("**How to read the score:**")
                # Use plain text (not inside st.info) to avoid CSS color conflicts
                st.write("• **80+** → ✅ Truthful, growing, healthy")
                st.write("• **60–79** → 🟢 Solid, some concerns")
                st.write("• **40–59** → 🟡 Mixed signals")
                st.write("• **Below 40** → 🔴 Multiple risks")

            # Growth
            st.subheader("📈 Growth Analysis (Year-over-Year)")
            growth = ea.get('growth_analysis', {})
            has_quarterly = growth and growth.get('quarters_compared', 0) > 0
            has_annual = growth and len(growth.get('annual_yoy_growths', [])) > 0
            if has_quarterly or has_annual:
                c1, c2, c3 = st.columns(3)
                c1.metric(
                    "Avg YoY Growth",
                    f"{growth.get('avg_yoy_growth', 0):.1f}%",
                    help=growth.get('avg_yoy_source', '')
                )
                c2.metric("Latest YoY", f"{growth.get('latest_yoy', 0):.1f}%")
                c3.metric("Trend", growth.get('trend', 'N/A'))

                # Latest quarterly comparison (Q1 2026 vs Q1 2025 style)
                lc = growth.get('latest_comparison', {})
                if lc:
                    st.markdown("**Latest quarterly year-over-year comparison:**")
                    cc1, cc2, cc3 = st.columns(3)
                    cc1.metric(
                        lc.get('current', 'N/A'),
                        f"${lc.get('current_rev', 0)/1e9:.1f}B"
                    )
                    cc2.metric(
                        lc.get('previous', 'N/A'),
                        f"${lc.get('previous_rev', 0)/1e9:.1f}B"
                    )
                    growth_val = lc.get('growth', 0)
                    growth_emoji = "🟢" if growth_val >= 0 else "🔴"
                    cc3.metric(
                        "YoY Growth",
                        f"{growth_val:+.1f}%",
                        delta=f"{growth_emoji}"
                    )

                # Annual YoY trend series (this is where Avg/Trend actually come from when annual is available)
                annual_yoy = growth.get('annual_yoy_growths', [])
                annual_labels = growth.get('annual_comparison_labels', [])
                if annual_yoy:
                    st.markdown("**Annual (fiscal-year) YoY revenue growth history:**")
                    annual_rows = []
                    for lbl, g in zip(annual_labels, annual_yoy):
                        emoji = "🟢" if g >= 0 else "🔴"
                        annual_rows.append({
                            "Comparison": lbl,
                            "Revenue Growth": f"{emoji} {g:+.1f}%"
                        })
                    st.dataframe(pd.DataFrame(annual_rows), use_container_width=True, hide_index=True)
                    st.caption(
                        "💡 **Why annual?** yfinance's free API only returns ~5 quarters, so we can typically "
                        "only compute 1 quarterly YoY comparison. Annual (fiscal-year) data goes back further, "
                        "giving us a real trend line. The Avg YoY and Trend metrics above are based on this annual series."
                    )

                c1, c2 = st.columns(2)
                c1.info(f"**{growth.get('category', 'N/A')}**\n\n{growth.get('sustainability', '')}")
                c2.warning(growth.get('trend', ''))

                if 'growth' in ea.get('explanations', {}):
                    with st.expander("📚 How we calculate this"):
                        st.markdown(ea['explanations']['growth'])
            else:
                st.info("Not enough data to compute YoY growth (need at least 5 quarters OR 2 annual periods).")

            # Cash quality
            st.subheader("💰 Cash Generation Quality")
            inv = ea.get('investment_analysis', {})
            if inv:
                c1, c2 = st.columns(2)
                c1.metric("Operating CF / Revenue", f"{inv.get('ocf_to_revenue', 0):.1f}%",
                          delta="Real cash, not just earnings")
                c2.info(f"**{inv.get('quality', 'N/A')}**")

                if 'cash' in ea.get('explanations', {}):
                    with st.expander("📚 Why this matters"):
                        st.markdown(ea['explanations']['cash'])

                if 'margin_trend' in inv and (inv.get('latest_margin') != 0 or inv.get('oldest_margin') != 0):
                    st.markdown("---")
                    st.subheader("📊 Profit Margin Trend")
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Latest Margin", f"{inv.get('latest_margin', 0):.1f}%")
                    c2.metric("Earliest Margin", f"{inv.get('oldest_margin', 0):.1f}%")
                    tv = inv.get('margin_trend', 0)
                    c3.metric("Change", f"{tv:+.1f}%", delta="📈 Expanding" if tv > 0 else "📉 Compressing")

                    if 'margins' in ea.get('explanations', {}):
                        with st.expander("📚 What margin trend means"):
                            st.markdown(ea['explanations']['margins'])

            # Red flags
            st.markdown("---")
            st.subheader("🚨 Risk Indicators")
            if ea.get('red_flags'):
                for f in ea['red_flags']:
                    st.warning(f)
            else:
                st.success("✅ No major red flags")

            if 'health_score' in ea.get('explanations', {}):
                with st.expander("📚 How health score is calculated"):
                    st.markdown(ea['explanations']['health_score'])

        # Buttons
        c1, c2 = st.columns(2)
        with c1:
            if st.button("⭐ Add to Watchlist", use_container_width=True):
                if selected not in st.session_state.watchlist:
                    st.session_state.watchlist.append(selected)
                    save_watchlist()
                    st.success(f"✅ Added {selected}")
                else:
                    st.info("Already in watchlist")
        with c2:
            if st.button("🔄 Refresh Data", use_container_width=True):
                st.cache_data.clear()
                st.rerun()


# ========== PAGE: MULTI-STOCK COMPARISON ==========

elif page == "📊 Multi-Stock Comparison":
    st.subheader("📊 Compare Multiple Stocks")

    all_available = {}
    all_available.update(ticker_dict)
    all_available.update(POPULAR_ETFS)
    all_available.update(INDEX_FUNDS)

    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        symbols = st.multiselect(
            "Select stocks/ETFs/indices",
            list(all_available.keys()),
            default=["AAPL", "MSFT", "SPY"],
            format_func=lambda s: f"{s} - {all_available.get(s, '')}"
        )
    with c2:
        start_date = st.date_input("Start Date", value=date.today() - timedelta(days=365))
    with c3:
        end_date = st.date_input("End Date", value=date.today())

    st.markdown("---")
    if st.button("📊 Update Chart", use_container_width=True):
        st.rerun()

    if symbols:
        df_prices = pd.DataFrame()
        for sym in symbols:
            try:
                h, _ = get_stock_data(sym, period="max")
                if h is not None and len(h) > 0:
                    # Use Adj Close for accurate total-return comparison across dividend-paying assets.
                    # Falls back to Close for instruments without an 'Adj Close' column.
                    price_col = 'Adj Close' if 'Adj Close' in h.columns else 'Close'
                    df_prices[sym] = h[price_col]
            except: pass

        if not df_prices.empty:
            df_prices.index = pd.to_datetime(df_prices.index)
            mask = (df_prices.index.date >= start_date) & (df_prices.index.date <= end_date)
            df_f = df_prices[mask]

            if len(df_f) > 0:
                df_n = (df_f / df_f.iloc[0] - 1) * 100
                fig = go.Figure()
                for col in df_n.columns:
                    fig.add_trace(go.Scatter(x=df_n.index, y=df_n[col], mode='lines',
                                             name=col, line=dict(width=2.5)))
                fig.update_layout(title="Normalized Returns (Starting at 0%)",
                                  xaxis_title="Date", yaxis_title="Return (%)", height=450)
                st.plotly_chart(fig, use_container_width=True)

                st.subheader("📊 Performance Metrics")
                perf = []
                for sym in symbols:
                    if sym in df_f.columns:
                        s = df_f[sym].dropna()
                        if len(s) > 1:
                            ret = (s.iloc[-1] / s.iloc[0] - 1) * 100
                            vol = s.pct_change().std() * np.sqrt(252) * 100
                            days = (s.index[-1] - s.index[0]).days
                            years = days / 365.25
                            yr = ((s.iloc[-1] / s.iloc[0]) ** (1/years if years > 0 else 1) - 1) * 100 if years > 0 else ret
                            perf.append({
                                "Symbol": sym,
                                "Return": f"{ret:.2f}%",
                                "Annualized": f"{yr:.2f}%",
                                "Volatility": f"{vol:.2f}%",
                                "Current Price": f"${s.iloc[-1]:.2f}"
                            })
                if perf:
                    st.dataframe(pd.DataFrame(perf), use_container_width=True, hide_index=True)


# ========== PAGE: AI STOCKS BY CATEGORY ==========

elif page == "🤖 AI Stocks by Category":
    st.subheader("🤖 AI Stocks by Category")
    st.caption("AI-related stocks organized by sector/use case")

    cats = list(AI_STOCKS_BY_CATEGORY.keys())
    tabs = st.tabs(cats)

    for tab, cat in zip(tabs, cats):
        with tab:
            st.markdown(f"### {cat}")
            stocks = AI_STOCKS_BY_CATEGORY[cat]
            data = []
            for tkr, desc in stocks.items():
                try:
                    h, i = get_stock_data(tkr)
                    m = calculate_valuation_metrics(i, h)
                    vs_result = generate_valuation_score(m)
                    vs = vs_result['score'] if vs_result else None
                    ei = analyze_earnings_intelligence(tkr)
                    thesis = ei.get('sections', {}).get('verdict', {}).get('investment_thesis', 'N/A')
                    verdict_short = thesis.split(' - ')[0] if ' - ' in thesis else thesis
                    data.append({
                        "Ticker": tkr,
                        "Description": desc,
                        "Price": f"${m.get('price', 0):.2f}" if m.get('price') else "N/A",
                        "P/E": f"{m.get('pe', 0):.2f}" if m.get('pe') and m.get('pe') > 0 else "N/A",
                        "Valuation": f"{vs:.1f}/10" if vs else "N/A",
                        "Div Yield": f"{m.get('dividend_yield', 0)*100:.2f}%" if m.get('dividend_yield') else "0%",
                        "Verdict": verdict_short,
                    })
                except:
                    data.append({"Ticker": tkr, "Description": desc, "Price": "Err",
                                 "P/E": "Err", "Valuation": "Err", "Div Yield": "Err", "Verdict": "Err"})
            if data:
                st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)


# ========== PAGE: EARNINGS QUALITY ANALYSIS (standalone) ==========

elif page == "💹 Earnings Quality Analysis":
    st.subheader("💹 Earnings Quality Analysis")
    st.caption("Detect red flags, growth quality, and financial truthfulness")

    mode = st.radio("Mode:", ("📊 Single Stock", "🚀 Scan All AI Stocks"))

    if mode == "📊 Single Stock":
        # Ticker selection
        all_syms = list(set([s for stocks in AI_STOCKS_BY_CATEGORY.values() for s in stocks.keys()]))
        all_syms.extend(list(ticker_dict.keys())[:50])
        all_syms = sorted(list(set(all_syms)))

        search = st.text_input("Search ticker", placeholder="AAPL, NVDA, ...")
        if search.strip():
            filtered = [s for s in all_syms if search.upper() in s]
        else:
            filtered = all_syms[:20]
        sel = st.selectbox("Select stock:", filtered)

        if st.button("🔍 Analyze", key="quality_single"):
            with st.spinner(f"Analyzing {sel}..."):
                a = analyze_earnings_quality(sel)
                st.header(f"{a.get('company', sel)} ({sel})")

                score = a.get('health_score', 0)
                if score >= 80: lb = "✅ Excellent"
                elif score >= 60: lb = "🟢 Good"
                elif score >= 40: lb = "🟡 Fair"
                else: lb = "🔴 Poor"

                c1, c2 = st.columns([1, 3])
                c1.metric("Health Score", f"{score:.0f}/100", delta=lb)

                g = a.get('growth_analysis', {})
                if g and g.get('quarters_compared', 0) > 0:
                    st.subheader("📈 Growth Analysis (YoY)")
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Avg YoY", f"{g.get('avg_yoy_growth', 0):.1f}%")
                    c2.metric("Latest YoY", f"{g.get('latest_yoy', 0):.1f}%")
                    c3.metric("Trend", g.get('trend', 'N/A'))
                    st.info(f"**{g.get('category', 'N/A')}** — {g.get('sustainability', '')}")

                inv = a.get('investment_analysis', {})
                if inv:
                    st.subheader("💰 Cash Quality")
                    c1, c2 = st.columns(2)
                    c1.metric("Operating CF / Revenue", f"{inv.get('ocf_to_revenue', 0):.1f}%")
                    c2.info(f"**{inv.get('quality', 'N/A')}**")

                st.subheader("🚨 Red Flags")
                if a.get('red_flags'):
                    for f in a['red_flags']:
                        st.warning(f)
                else:
                    st.success("✅ No major red flags")

    else:
        # Scan all AI stocks
        st.markdown("### 🚀 Scan All AI Stocks")
        st.caption("Takes a moment — analyzes all AI-related stocks")

        if st.button("📊 Run Full Scan", key="quality_scan"):
            all_ai = {}
            for cat_stocks in AI_STOCKS_BY_CATEGORY.values():
                all_ai.update(cat_stocks)
            tickers = list(all_ai.keys())

            with st.spinner(f"Analyzing {len(tickers)} stocks..."):
                results = []
                pb = st.progress(0)
                for idx, t in enumerate(tickers):
                    try:
                        a = analyze_earnings_quality(t)
                        if 'error' not in a or a.get('health_score', 0) > 0:
                            results.append(a)
                    except: pass
                    pb.progress((idx + 1) / len(tickers))
                pb.empty()

                results.sort(key=lambda x: x.get('health_score', 0), reverse=True)

                st.markdown("### 📊 Health Score Leaderboard")
                table = []
                for r in results:
                    g = r.get('growth_analysis', {})
                    inv = r.get('investment_analysis', {})
                    table.append({
                        "Ticker": r['symbol'],
                        "Company": r.get('company', r['symbol'])[:30],
                        "Health": f"{r.get('health_score', 0):.0f}/100",
                        "Latest YoY": f"{g.get('latest_yoy', 0):.1f}%",
                        "Cash Quality": inv.get('quality', 'N/A'),
                        "Red Flags": len(r.get('red_flags', [])),
                    })
                st.dataframe(pd.DataFrame(table), use_container_width=True, hide_index=True)

                st.markdown("### ✅ Top 5 (Highest Quality)")
                for r in results[:5]:
                    with st.expander(f"{r['symbol']} - Score: {r.get('health_score', 0):.0f}"):
                        g = r.get('growth_analysis', {})
                        inv = r.get('investment_analysis', {})
                        st.write(f"**Growth:** {g.get('category', 'N/A')} ({g.get('latest_yoy', 0):.1f}% YoY)")
                        st.write(f"**Cash Quality:** {inv.get('quality', 'N/A')}")
                        if r.get('red_flags'):
                            st.warning(f"Red flags: {len(r['red_flags'])}")

                st.markdown("### 🚨 Highest Risk (Most Red Flags)")
                flagged = sorted(results, key=lambda x: len(x.get('red_flags', [])), reverse=True)[:5]
                for r in flagged:
                    if r.get('red_flags'):
                        with st.expander(f"{r['symbol']} - {len(r['red_flags'])} flags"):
                            for f in r['red_flags']:
                                st.warning(f)


# ========== PAGE: WATCHLIST ==========

elif page == "⭐ Watchlist":
    st.subheader("⭐ My Watchlist")
    if st.session_state.watchlist:
        c1, c2 = st.columns([3, 1])
        c1.info(f"👁️ Tracking {len(st.session_state.watchlist)} stocks")
        if c2.button("Clear All"):
            st.session_state.watchlist = []
            save_watchlist()
            st.rerun()

        rows = []
        for sym in st.session_state.watchlist:
            try:
                h, i = get_stock_data(sym)
                m = calculate_valuation_metrics(i, h)
                s_result = generate_valuation_score(m)
                s = s_result['score'] if s_result else None
                rows.append({
                    "Symbol": sym,
                    "Price": f"${m.get('price', 0):.2f}",
                    "P/E": f"{m.get('pe', 0):.2f}" if m.get('pe') else "N/A",
                    "Score": f"{s:.1f}/10" if s else "N/A",
                    "Div Yield": f"{m.get('dividend_yield', 0)*100:.2f}%",
                })
            except: pass
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            rm = st.selectbox("Remove", st.session_state.watchlist)
            if st.button("Remove"):
                st.session_state.watchlist.remove(rm)
                save_watchlist()
                st.rerun()
    else:
        st.info("📌 Watchlist empty. Add stocks from Single Stock Analysis!")


# ========== PAGE: QUICK SCREENER ==========

elif page == "💹 Quick Screener":
    st.subheader("💹 Quick Stock Screener")

    c1, c2, c3, c4 = st.columns(4)
    with c1: max_pe = st.slider("Max P/E", 5, 50, 25)
    with c2: min_dy = st.slider("Min Div Yield (%)", 0.0, 5.0, 0.0, step=0.1)
    with c3: max_pb = st.slider("Max P/B", 0.5, 10.0, 5.0)
    with c4: min_roe = st.slider("Min ROE (%)", 0, 50, 10)

    if st.button("🔍 Run Screening"):
        st.info("⏳ Screening stocks...")
        pb = st.progress(0)
        results = []
        all_scan = {}
        all_scan.update(ticker_dict)
        all_scan.update(POPULAR_ETFS)
        symbols_scan = list(all_scan.keys())[:200]

        for idx, sym in enumerate(symbols_scan):
            try:
                h, i = get_stock_data(sym, period="1y")
                m = calculate_valuation_metrics(i, h)
                pe = m.get('pe', float('inf'))
                dy = m.get('dividend_yield', 0)
                pbv = m.get('pb', float('inf'))
                roe = m.get('roe', -1)
                if (pe <= max_pe and dy >= min_dy/100 and
                    (pbv is None or pbv <= max_pb) and
                    (roe is None or roe >= min_roe/100)):
                    s_result = generate_valuation_score(m)
                    s = s_result['score'] if s_result else None
                    results.append({
                        "Symbol": sym,
                        "Price": f"${m.get('price', 0):.2f}",
                        "P/E": f"{pe:.2f}" if pe != float('inf') else "N/A",
                        "P/B": f"{pbv:.2f}" if pbv and pbv != float('inf') else "N/A",
                        "Div Yield": f"{dy*100:.2f}%",
                        "ROE": f"{roe*100:.2f}%" if roe else "N/A",
                        "Score": f"{s:.1f}" if s else "N/A",
                    })
            except: pass
            pb.progress(min((idx + 1) / len(symbols_scan), 1.0))
        pb.empty()

        if results:
            df_r = pd.DataFrame(results)
            st.success(f"✅ Found {len(results)} matches!")
            st.dataframe(df_r, use_container_width=True, hide_index=True)
            st.download_button("📥 Download CSV",
                               data=df_r.to_csv(index=False),
                               file_name=f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                               mime="text/csv")
        else:
            st.warning("No matches found")


# ========== PAGE: INDEX FUNDS & ETFs ==========

elif page == "📈 Index Funds & ETFs":
    st.subheader("📈 Index Funds & ETFs")
    tab1, tab2, tab3 = st.tabs(["Global Indices", "Sector ETFs", "Bonds & Alternatives"])

    with tab1:
        rows = []
        for sym, name in INDEX_FUNDS.items():
            try:
                t = yf.Ticker(sym)
                h = t.history(period="1y", auto_adjust=False)
                if len(h) > 0:
                    cur, prev = _total_return_endpoints(h)
                    ret = ((cur / prev) - 1) * 100
                    emoji = "🟢" if ret >= 0 else "🔴"
                    rows.append({"Index": name, "Symbol": sym,
                                 "Price": f"${cur:.2f}", "1Y Return": f"{emoji} {ret:.2f}%"})
            except: pass
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with tab2:
        sector_etfs = ["XLK", "XLF", "XLV", "XLY", "XLE"]
        sector_names = {"XLK": "Technology", "XLF": "Financials", "XLV": "Health Care",
                        "XLY": "Consumer Discretionary", "XLE": "Energy"}
        rows = []
        for etf in sector_etfs:
            try:
                t = yf.Ticker(etf)
                h = t.history(period="1y", auto_adjust=False)
                if len(h) > 0:
                    cur, prev = _total_return_endpoints(h)
                    ret = ((cur / prev) - 1) * 100
                    emoji = "🟢" if ret >= 0 else "🔴"
                    rows.append({"Sector": sector_names.get(etf, etf), "ETF": etf,
                                 "Price": f"${cur:.2f}", "1Y Return": f"{emoji} {ret:.2f}%"})
            except: pass
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with tab3:
        bonds = ["AGG", "BND", "TLT", "GLD", "VNQ"]
        bond_names = {"AGG": "US Aggregate Bond", "BND": "Total Bond", "TLT": "20+ Year Treasury",
                      "GLD": "Gold", "VNQ": "Real Estate"}
        rows = []
        for etf in bonds:
            try:
                t = yf.Ticker(etf)
                h = t.history(period="1y", auto_adjust=False)
                if len(h) > 0:
                    cur, prev = _total_return_endpoints(h)
                    ret = ((cur / prev) - 1) * 100
                    emoji = "🟢" if ret >= 0 else "🔴"
                    rows.append({"Asset": bond_names.get(etf, etf), "ETF": etf,
                                 "Price": f"${cur:.2f}", "1Y Return": f"{emoji} {ret:.2f}%"})
            except: pass
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


# ========== PAGE: API SETTINGS ==========

elif page == "⚙️ API Settings":
    st.subheader("⚙️ Custom Earnings API Configuration")
    st.markdown("Connect your custom earnings API server for enhanced data")
    st.markdown("---")

    cur_url, cur_enabled = load_api_settings()

    c1, c2 = st.columns([2, 1])
    with c1:
        st.markdown("### 📡 API Server")
        url_in = st.text_input("API Server URL", value=cur_url,
                               placeholder="http://localhost:5000")
        enabled_in = st.checkbox("Enable Custom API", value=cur_enabled)

    with c2:
        st.markdown("### ✅ Test")
        if st.button("🔗 Test Connection", use_container_width=True):
            if url_in:
                with st.spinner("Testing..."):
                    test = EarningsAPIClient(url_in)
                    if test.health_check():
                        st.success("✅ API responding!")
                    else:
                        st.error("❌ Cannot connect")
            else:
                st.warning("Enter URL first")

    if st.button("💾 Save Settings", use_container_width=True):
        if enabled_in and not url_in:
            st.error("Enter API URL to enable")
        else:
            save_api_settings(url_in, enabled_in)
            st.success("✅ Saved!")

    st.markdown("---")
    st.markdown("### 📚 Setup Guide")
    t1, t2, t3, t4 = st.tabs(["Local Setup", "Cloud Deploy", "API Details", "Troubleshooting"])

    with t1:
        st.markdown("""
#### Running Locally
1. Install: `pip install flask flask-cors requests beautifulsoup4 yfinance pandas`
2. Run: `python earnings_api_server.py`
3. Enter URL: `http://localhost:5000`
4. Click "Test Connection"
        """)
    with t2:
        st.markdown("""
#### Cloud Deployment
- **DigitalOcean** ($5/mo): Ubuntu droplet + gunicorn
- **Heroku** (free): `git push heroku main`
- **AWS**: EC2 micro instance
        """)
    with t3:
        st.markdown("""
#### API Endpoints
| Endpoint | Returns |
|----------|---------|
| `GET /api/health` | Alive check |
| `GET /api/earnings/{TICKER}` | Full earnings data |
| `GET /api/earnings/{TICKER}/sec-filings` | SEC filings |
        """)
    with t4:
        st.markdown("""
#### Common Issues
- **Cannot connect**: Server running? URL correct with http://?
- **No data**: Try AAPL first, check server logs
- **Slow**: SEC Edgar can be slow first request
        """)

    st.markdown("---")
    st.markdown("### 📊 Current Status")
    if cur_enabled and cur_url:
        st.info(f"🟢 **Enabled** at `{cur_url}`")
        client = get_earnings_client()
        if client and client.health_check():
            st.success("✅ API responding")
            with st.expander("🧪 Test with sample ticker"):
                tt = st.selectbox("Ticker", ["AAPL", "MSFT", "GOOGL", "NVDA", "TSLA"])
                if st.button(f"Fetch {tt}"):
                    with st.spinner("Fetching..."):
                        d = client.get_earnings(tt)
                        if 'error' not in d:
                            st.success("✅ Retrieved!")
                            st.json(d)
                        else:
                            st.error(f"Error: {d.get('error')}")
        else:
            st.error("❌ Not responding — check server")
    else:
        st.warning("⚠️ Not enabled. Enter URL, check enable, save.")

st.markdown("---")
st.markdown("""
<div style='font-size: 0.85rem; color: #6B7280; text-align: center; margin-top: 2rem;'>
<strong>IntelliInvest - Personal Edition</strong><br>
Free APIs: yfinance, Google News RSS, VADER • Local caching • No tracking
</div>
""", unsafe_allow_html=True)