"""CSV storage and calculations for portfolio positions."""

from pathlib import Path
import math
import re
from datetime import date, datetime
from uuid import uuid4

import pandas as pd


DATA_FOLDER = Path(__file__).parent / "data"
PORTFOLIO_FILE = DATA_FOLDER / "portfolio.csv"
PORTFOLIO_COLUMNS = ["Lot ID", "Symbol", "Quantity", "Buy Price", "Buy Date", "Currency"]
VIEW_COLUMNS = [
    "Lot ID",
    "Symbol",
    "Quantity",
    "Buy Price",
    "Buy Date",
    "Currency",
    "Current Price",
    "Price Date",
    "Price Status",
    "Invested Amount",
    "Current Value",
    "Profit/Loss",
    "Profit/Loss %",
]

SYMBOL_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*(?:\.[A-Z]{1,4})?$")


def normalize_symbol(symbol: str) -> str:
    """Normalize and validate a ticker symbol."""
    normalized = symbol.strip().upper()
    if not normalized:
        raise ValueError("Enter a stock symbol.")
    if not SYMBOL_PATTERN.fullmatch(normalized):
        raise ValueError("Enter a valid symbol, for example AAPL or TCS.NS.")
    return normalized


def currency_for_symbol(symbol: str) -> str:
    """Return INR for .NS symbols and USD for every other symbol."""
    return "INR" if normalize_symbol(symbol).endswith(".NS") else "USD"


def currency_symbol(currency: str) -> str:
    """Return the display symbol for a stored currency."""
    return "₹" if currency == "INR" else "$"


def validate_quantity(quantity: float) -> int:
    """Validate a whole-number quantity and return it as an integer."""
    if not math.isfinite(float(quantity)) or float(quantity) <= 0:
        raise ValueError("Quantity must be greater than zero.")
    if float(quantity).is_integer() is False:
        raise ValueError("Quantity must be a positive whole number.")
    return int(quantity)


def validate_buy_price(buy_price: float) -> float:
    """Validate a positive finite purchase price."""
    value = float(buy_price)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Buy price must be greater than zero.")
    return value


def validate_buy_date(buy_date: str) -> str:
    """Validate an ISO buy date and ensure it is not in the future."""
    parsed = datetime.strptime(buy_date, "%Y-%m-%d").date()
    if parsed > date.today():
        raise ValueError("Buy date cannot be in the future.")
    return parsed.isoformat()


def load_portfolio() -> pd.DataFrame:
    """Load saved positions from CSV, creating an empty portfolio if needed."""
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)
    if not PORTFOLIO_FILE.exists():
        empty_portfolio = pd.DataFrame(columns=PORTFOLIO_COLUMNS)
        save_portfolio(empty_portfolio)
        return empty_portfolio
    try:
        stocks = pd.read_csv(PORTFOLIO_FILE)
    except (OSError, pd.errors.ParserError) as error:
        raise ValueError(f"Could not read {PORTFOLIO_FILE}: {error}") from error
    missing_columns = [column for column in PORTFOLIO_COLUMNS if column not in stocks.columns]
    if missing_columns:
        # Migrate the original three-column CSV format in place.
        for column in ["Lot ID", "Currency"]:
            if column not in stocks.columns:
                stocks[column] = (
                    [str(uuid4()) for _ in range(len(stocks))]
                    if column == "Lot ID"
                    else stocks["Symbol"].map(currency_for_symbol)
                )
        save_portfolio(stocks)
    return stocks[PORTFOLIO_COLUMNS]


def save_portfolio(stocks: pd.DataFrame) -> None:
    """Save all portfolio positions to the CSV file."""
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)
    for column in PORTFOLIO_COLUMNS:
        if column not in stocks.columns:
            raise ValueError(f"Portfolio is missing column: {column}")
    stocks[PORTFOLIO_COLUMNS].to_csv(PORTFOLIO_FILE, index=False)


def add_stock(
    stocks: pd.DataFrame,
    symbol: str,
    quantity: float,
    buy_price: float,
    buy_date: str,
) -> pd.DataFrame:
    """Validate a stock entry and return a portfolio with the new position."""
    symbol = normalize_symbol(symbol)
    quantity = validate_quantity(quantity)
    buy_price = validate_buy_price(buy_price)
    buy_date = validate_buy_date(buy_date)
    currency = currency_for_symbol(symbol)
    lot_id = str(uuid4())
    new_stock = pd.DataFrame(
        [[lot_id, symbol, quantity, buy_price, buy_date, currency]],
        columns=PORTFOLIO_COLUMNS,
    )
    return pd.concat([stocks, new_stock], ignore_index=True)


def remove_lot(stocks: pd.DataFrame, lot_id: str) -> tuple[pd.DataFrame, int]:
    """Remove one individual lot by its stable lot ID."""
    matching_rows = stocks["Lot ID"].astype(str) == str(lot_id)
    removed_count = int(matching_rows.sum())
    remaining = stocks.loc[~matching_rows, PORTFOLIO_COLUMNS].reset_index(drop=True)
    return remaining, removed_count


def update_lot(
    stocks: pd.DataFrame,
    lot_id: str,
    symbol: str,
    quantity: float,
    buy_price: float,
    buy_date: str,
) -> pd.DataFrame:
    """Update one individual lot while preserving its lot ID."""
    symbol = normalize_symbol(symbol)
    quantity = validate_quantity(quantity)
    buy_price = validate_buy_price(buy_price)
    buy_date = validate_buy_date(buy_date)
    matching = stocks["Lot ID"].astype(str) == str(lot_id)
    if not matching.any():
        raise ValueError("The selected lot no longer exists.")
    updated = stocks.copy()
    updated.loc[matching, ["Symbol", "Quantity", "Buy Price", "Buy Date", "Currency"]] = [
        symbol,
        quantity,
        buy_price,
        buy_date,
        currency_for_symbol(symbol),
    ]
    return updated


def remove_stock(stocks: pd.DataFrame, symbol: str) -> tuple[pd.DataFrame, int]:
    """Remove every saved position for a symbol and return the count removed."""
    matching_rows = stocks["Symbol"].str.upper() == symbol.upper()
    removed_count = int(matching_rows.sum())
    remaining_stocks = stocks.loc[~matching_rows, PORTFOLIO_COLUMNS].reset_index(drop=True)
    return remaining_stocks, removed_count


def calculate_portfolio(
    stocks: pd.DataFrame,
    current_prices: dict[str, float | None],
    price_dates: dict[str, str | None] | None = None,
    price_status: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Calculate market value and P/L for priced and unpriced lots separately."""
    results = stocks.copy()
    if results.empty:
        return pd.DataFrame(columns=VIEW_COLUMNS)

    price_dates = price_dates or {}
    price_status = price_status or {}
    results["Current Price"] = results["Symbol"].map(current_prices)
    results["Price Date"] = results["Symbol"].map(price_dates)
    results["Price Status"] = results["Symbol"].map(
        lambda symbol: price_status.get(symbol, "Price unavailable")
    )
    results["Invested Amount"] = results["Quantity"] * results["Buy Price"]
    results["Current Value"] = results["Quantity"] * results["Current Price"]
    results["Profit/Loss"] = results["Current Value"] - results["Invested Amount"]
    results["Profit/Loss"] = results["Profit/Loss"].where(results["Current Price"].notna())
    results["Profit/Loss %"] = results["Profit/Loss"] / results["Invested Amount"] * 100
    results.loc[results["Current Price"].isna(), "Current Value"] = pd.NA
    results.loc[results["Current Price"].isna(), "Profit/Loss %"] = pd.NA
    return results[VIEW_COLUMNS]


def portfolio_totals(stocks: pd.DataFrame) -> tuple[float, float, float]:
    """Return totals for the same set of priced holdings."""
    available = stocks.dropna(subset=["Current Price"])
    invested = float(available["Invested Amount"].sum())
    current_value = float(available["Current Value"].sum())
    profit_loss = current_value - invested
    profit_loss_percent = (profit_loss / invested * 100) if invested else 0.0
    return current_value, profit_loss, profit_loss_percent


def format_portfolio(stocks: pd.DataFrame) -> pd.DataFrame:
    """Format numeric portfolio values as readable currency and percentages."""
    display = stocks.copy()
    for column in ["Buy Price", "Current Price", "Invested Amount", "Current Value", "Profit/Loss"]:
        display[column] = [
            "Unavailable"
            if pd.isna(value)
            else f"{currency_symbol(currency)}{value:,.2f}"
            for currency, value in zip(display["Currency"], display[column])
        ]
    display["Quantity"] = display["Quantity"].map(lambda value: f"{value:g}")
    display["Profit/Loss %"] = display["Profit/Loss %"].map(
        lambda value: "Unavailable" if pd.isna(value) else f"{value:+.2f}%"
    )
    return display
