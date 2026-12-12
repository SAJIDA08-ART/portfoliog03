"""Terminal menu for the Stock Portfolio Tracker & Trend Analyzer."""

import math
from datetime import date, datetime

import pandas as pd

import analysis
import charts
import portfolio


def currency_symbol(symbol: str) -> str:
    """Return rupees for NSE symbols and dollars for all other symbols."""
    return "₹" if symbol.strip().upper().endswith(".NS") else "$"


def print_portfolio_totals(stocks: pd.DataFrame) -> None:
    """Print portfolio totals separately so different currencies are not added."""
    available = stocks.dropna(subset=["Current Price"])
    if available.empty:
        print("\nNo priced positions are available for totals.")
        return

    for is_inr, currency, label in [(False, "$", "USD"), (True, "₹", "INR")]:
        mask = available["Symbol"].str.upper().str.endswith(".NS") == is_inr
        currency_stocks = available.loc[mask]
        if currency_stocks.empty:
            continue
        invested = float(currency_stocks["Invested Amount"].sum())
        total_value = float(currency_stocks["Current Value"].sum())
        profit_loss = float(currency_stocks["Profit/Loss"].sum())
        total_percent = profit_loss / invested * 100 if invested else 0.0
        print(f"\nTotal portfolio value ({label} positions): {currency}{total_value:,.2f}")
        print(
            f"Total profit/loss ({label} positions):     "
            f"{currency}{profit_loss:,.2f} ({total_percent:+.2f}%)"
        )


def show_portfolio() -> pd.DataFrame:
    """Load the portfolio, fetch prices, and print each position and totals."""
    stocks = portfolio.load_portfolio()
    if stocks.empty:
        print("\nYour portfolio is empty. Add a stock to get started.")
        return portfolio.calculate_portfolio(stocks, {})

    prices = {}
    for symbol in stocks["Symbol"].unique():
        try:
            history, source = analysis.get_stock_history(symbol)
            prices[symbol] = float(history["Close"].iloc[-1])
            if source != "Yahoo Finance":
                print(f"  {symbol}: using {source}")
        except Exception as error:
            print(f"  Could not get a price for {symbol}: {error}")
            prices[symbol] = None

    priced_stocks = portfolio.calculate_portfolio(stocks, prices)
    if priced_stocks["Current Price"].isna().any():
        print("Some prices are unavailable, so those positions are not included in totals.")
    print("\nPORTFOLIO")
    print(portfolio.format_portfolio(priced_stocks).to_string(index=False))
    print_portfolio_totals(priced_stocks)
    return priced_stocks


def add_stock() -> None:
    """Ask for a stock's purchase details and save it to the portfolio CSV."""
    try:
        symbol = input("Stock symbol (for example AAPL): ").strip().upper()
        quantity_input = input("Quantity (positive whole number, for example 10): ").strip()
        try:
            quantity = int(quantity_input)
        except ValueError as error:
            raise ValueError("Quantity must be a positive whole number, for example 10.") from error
        if quantity <= 0:
            raise ValueError("Quantity must be a positive whole number greater than zero.")

        currency = currency_symbol(symbol)
        price_input = input(
            f"Buy price per share ({currency}, positive number, for example 125.50): "
        ).strip()
        try:
            buy_price = float(price_input)
        except ValueError as error:
            raise ValueError("Buy price must be a positive number, for example 125.50.") from error
        if not math.isfinite(buy_price) or buy_price <= 0:
            raise ValueError("Buy price must be a positive number greater than zero.")

        date_input = input(
            "Buy date (for example 2026-01-15, 15-01-2026, "
            "15/01/2026, or 15 JAN 2026): "
        ).strip()
        date_formats = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y")
        parsed_date = None
        for date_format in date_formats:
            try:
                parsed_date = datetime.strptime(date_input, date_format).date()
                break
            except ValueError:
                continue
        if parsed_date is None:
            raise ValueError(
                "Enter a valid date as YYYY-MM-DD, DD-MM-YYYY, "
                "DD/MM/YYYY, or DD MON YYYY (for example 15 JAN 2026)."
            )
        if parsed_date > date.today():
            raise ValueError("Buy date cannot be in the future.")
        buy_date = parsed_date.isoformat()

        stocks = portfolio.load_portfolio()
        updated_stocks = portfolio.add_stock(stocks, symbol, quantity, buy_price, buy_date)
        portfolio.save_portfolio(updated_stocks)
        print(f"Added {quantity:g} shares of {symbol}.")
    except ValueError as error:
        print(f"Invalid input: {error}")
    except OSError as error:
        print(f"Could not save the portfolio: {error}")


def remove_stock() -> None:
    """Remove all portfolio entries for the stock symbol entered by the user."""
    stocks = portfolio.load_portfolio()
    if stocks.empty:
        print("\nYour portfolio is already empty.")
        return
    print("\nCurrent stocks:", ", ".join(sorted(stocks["Symbol"].unique())))
    symbol = input("Enter the symbol to remove: ").strip().upper()
    updated_stocks, removed_count = portfolio.remove_stock(stocks, symbol)
    if removed_count == 0:
        print(f"No entries found for {symbol}.")
        return
    try:
        portfolio.save_portfolio(updated_stocks)
        print(f"Removed {removed_count} entr{'y' if removed_count == 1 else 'ies'} for {symbol}.")
    except OSError as error:
        print(f"Could not save the portfolio: {error}")


def show_trend_analysis() -> None:
    """Print moving averages, returns, price range, and trend for a symbol."""
    symbol = input("Stock symbol to analyze: ").strip().upper()
    if not symbol:
        print("Please enter a stock symbol.")
        return
    try:
        history, source = analysis.get_stock_history(symbol)
        results = analysis.analyze_trend(history)
        currency = currency_symbol(symbol)
        print(f"\nTREND ANALYSIS — {symbol} ({source})")
        print(f"Latest closing price: {currency}{results['latest_price']:.2f}")
        print(f"20-day moving average: {currency}{results['sma_20']:.2f}")
        if pd.isna(results["sma_50"]):
            print("50-day moving average: not enough price history")
        else:
            print(f"50-day moving average: {currency}{results['sma_50']:.2f}")
        print(f"Daily return: {results['latest_daily_return']:+.2f}%")
        print(f"Highest price: {currency}{results['highest_price']:.2f}")
        print(f"Lowest price: {currency}{results['lowest_price']:.2f}")
        print(f"Signal: {results['signal']}")
        print("\nRecent daily returns:")
        recent_returns = results["daily_returns"].dropna().tail(5)
        for day, value in recent_returns.items():
            print(f"  {day.date()}: {value * 100:+.2f}%")
        if source != "Yahoo Finance":
            print("Note: The price history above is sample data and is not a live quote.")
    except Exception as error:
        print(f"Could not analyze {symbol}: {error}")


def show_charts() -> None:
    """Open price, allocation, and per-stock profit/loss charts."""
    stocks = portfolio.load_portfolio()
    if stocks.empty:
        print("\nAdd a stock before viewing portfolio charts.")
        return

    priced_stocks = show_portfolio()
    chart_stocks = priced_stocks.dropna(subset=["Current Price"])
    if chart_stocks.empty:
        print("No current prices are available for the portfolio charts.")
        return

    symbols = chart_stocks["Symbol"].unique().tolist()
    try:
        for symbol in symbols:
            history, source = analysis.get_stock_history(symbol)
            print(f"Opening price chart for {symbol} ({source})...")
            charts.show_price_chart(history, symbol)
        charts.show_allocation_chart(chart_stocks)
        charts.show_profit_loss_chart(chart_stocks)
    except Exception as error:
        print(f"Could not create the charts: {error}")


def main() -> None:
    """Run the interactive portfolio menu until the user chooses to exit."""
    print("=" * 54)
    print(" STOCK PORTFOLIO TRACKER & TREND ANALYZER")
    print("=" * 54)
    while True:
        print(
            "\n1. Add a stock"
            "\n2. Remove a stock"
            "\n3. View portfolio and totals"
            "\n4. Analyze a stock trend"
            "\n5. Show charts"
            "\n6. Exit"
        )
        try:
            choice = input("Choose an option (1-6): ").strip()
            if choice == "1":
                add_stock()
            elif choice == "2":
                remove_stock()
            elif choice == "3":
                show_portfolio()
            elif choice == "4":
                show_trend_analysis()
            elif choice == "5":
                show_charts()
            elif choice == "6":
                print("Goodbye!")
                break
            else:
                print("Please choose a number from 1 to 6.")
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break


if __name__ == "__main__":
    main()
