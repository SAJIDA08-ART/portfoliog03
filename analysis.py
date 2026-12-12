"""Stock price history and trend calculations."""

from pathlib import Path
import pandas as pd
import yfinance as yf


SAMPLE_FILE = Path(__file__).parent / "data" / "sample_prices.csv"
PRICE_CACHE_FILE = Path(__file__).parent / "data" / "price_cache.csv"


def load_sample_history(symbol: str) -> pd.DataFrame:
    """Load a symbol's historical closing prices from the offline sample CSV."""
    if not SAMPLE_FILE.exists():
        raise FileNotFoundError(f"Sample price file not found: {SAMPLE_FILE}")
    sample_data = pd.read_csv(SAMPLE_FILE, parse_dates=["Date"])
    if symbol not in sample_data.columns:
        available_symbols = [column for column in sample_data.columns if column != "Date"]
        raise ValueError(
            f"{symbol} is not in the sample price CSV. "
            f"Sample symbols: {', '.join(available_symbols)}."
        )
    history = sample_data[["Date", symbol]].rename(columns={symbol: "Close"})
    history = history.dropna(subset=["Close"]).set_index("Date").sort_index()
    if history.empty:
        raise ValueError(f"The sample CSV has no prices for {symbol}.")
    return history


def get_stock_history(
    symbol: str,
    demo_mode: bool = False,
    timeout_seconds: int = 10,
) -> tuple[pd.DataFrame, str]:
    """Download six months of prices with an optional explicit demo fallback."""
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Stock symbol cannot be blank.")
    try:
        history = yf.Ticker(symbol).history(
            period="6mo",
            auto_adjust=True,
            timeout=timeout_seconds,
        )
        if history.empty or "Close" not in history.columns:
            raise ValueError("Yahoo Finance returned no closing-price history.")
        history = history[["Close"]].dropna().sort_index()
        if history.empty:
            raise ValueError("Yahoo Finance returned no usable closing prices.")
        return history, "Yahoo Finance"
    except Exception as download_error:
        if not demo_mode:
            raise RuntimeError("Symbol data could not be retrieved from Yahoo Finance.") from download_error
        try:
            sample_history = load_sample_history(symbol)
            source = "demo sample data"
            return sample_history, source
        except (OSError, ValueError, pd.errors.ParserError) as sample_error:
            raise RuntimeError(
                f"Yahoo Finance download failed ({download_error}); "
                f"sample data is unavailable ({sample_error})."
            ) from sample_error


def load_price_cache() -> pd.DataFrame:
    """Load cached successful prices, or return an empty cache."""
    if not PRICE_CACHE_FILE.exists():
        return pd.DataFrame(columns=["Symbol", "Price", "Price Date"])
    try:
        cache = pd.read_csv(PRICE_CACHE_FILE)
    except (OSError, pd.errors.ParserError):
        return pd.DataFrame(columns=["Symbol", "Price", "Price Date"])
    required = {"Symbol", "Price", "Price Date"}
    if not required.issubset(cache.columns):
        return pd.DataFrame(columns=["Symbol", "Price", "Price Date"])
    return cache


def save_cached_price(symbol: str, price: float, price_date: str) -> None:
    """Save or replace the last successful live price for a symbol."""
    cache = load_price_cache()
    row = pd.DataFrame([[symbol.upper(), float(price), price_date]], columns=["Symbol", "Price", "Price Date"])
    cache = cache[cache["Symbol"].astype(str).str.upper() != symbol.upper()]
    cache = pd.concat([cache, row], ignore_index=True)
    PRICE_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cache.to_csv(PRICE_CACHE_FILE, index=False)


def analyze_trend(history: pd.DataFrame) -> dict[str, object]:
    """Calculate moving averages, returns, price range, and trend direction."""
    if history.empty or "Close" not in history.columns:
        raise ValueError("Price history must contain closing prices.")
    result = history.copy().sort_index()
    result["Daily Return"] = result["Close"].pct_change()
    result["20-day MA"] = result["Close"].rolling(window=20).mean()
    result["50-day MA"] = result["Close"].rolling(window=50).mean()
    latest_price = float(result["Close"].iloc[-1])
    sma_20 = (
        float(result["20-day MA"].iloc[-1])
        if len(result) >= 20 and pd.notna(result["20-day MA"].iloc[-1])
        else float("nan")
    )
    sma_50_value = result["50-day MA"].iloc[-1]
    sma_50 = float(sma_50_value) if pd.notna(sma_50_value) else float("nan")
    if len(result) >= 50 and pd.notna(sma_20) and pd.notna(sma_50):
        signal = "Uptrend" if latest_price > sma_20 and sma_20 > sma_50 else "Downtrend"
    else:
        signal = "Insufficient history"
    latest_daily_return = result["Daily Return"].iloc[-1]
    return {
        "history": result,
        "latest_price": latest_price,
        "sma_20": sma_20,
        "sma_50": sma_50,
        "latest_daily_return": float(latest_daily_return * 100)
        if pd.notna(latest_daily_return)
        else 0.0,
        "daily_returns": result["Daily Return"],
        "highest_price": float(result["Close"].max()),
        "lowest_price": float(result["Close"].min()),
        "signal": signal,
    }
