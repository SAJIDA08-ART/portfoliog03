"""Matplotlib charts for stock prices and portfolio positions."""

import matplotlib.pyplot as plt
import pandas as pd


def show_price_chart(history: pd.DataFrame, symbol: str) -> None:
    """Plot closing prices with 20-day and 50-day moving averages."""
    prices = history.copy().sort_index()
    prices["20-day MA"] = prices["Close"].rolling(window=20).mean()
    prices["50-day MA"] = prices["Close"].rolling(window=50).mean()

    plt.figure(figsize=(11, 6))
    plt.plot(prices.index, prices["Close"], label="Closing price", color="royalblue")
    plt.plot(prices.index, prices["20-day MA"], label="20-day moving average", color="orange")
    plt.plot(prices.index, prices["50-day MA"], label="50-day moving average", color="green")
    plt.title(f"{symbol} Stock Price and Moving Averages")
    plt.xlabel("Date")
    plt.ylabel("Price ($)")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


def show_allocation_chart(stocks: pd.DataFrame) -> None:
    """Plot each stock's share of the total current portfolio value."""
    allocation = stocks.groupby("Symbol")["Current Value"].sum()
    allocation = allocation[allocation > 0]
    if allocation.empty:
        print("There is no current value to show in the allocation chart.")
        return
    plt.figure(figsize=(8, 6))
    plt.pie(allocation, labels=allocation.index, autopct="%1.1f%%", startangle=90)
    plt.title("Portfolio Allocation by Stock")
    plt.axis("equal")
    plt.tight_layout()
    plt.show()


def show_profit_loss_chart(stocks: pd.DataFrame) -> None:
    """Plot the profit or loss for each stock position."""
    profit_loss = stocks.groupby("Symbol")["Profit/Loss"].sum()
    if profit_loss.empty:
        print("There is no profit/loss data to show.")
        return
    colors = ["seagreen" if value >= 0 else "indianred" for value in profit_loss]
    plt.figure(figsize=(9, 6))
    plt.bar(profit_loss.index, profit_loss.values, color=colors)
    plt.axhline(0, color="black", linewidth=0.8)
    plt.title("Profit/Loss by Stock")
    plt.xlabel("Stock symbol")
    plt.ylabel("Profit/Loss ($)")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.show()
