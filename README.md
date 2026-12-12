# Stock Portfolio Tracker & Trend Analyzer

A beginner-friendly Python project with a terminal app and a Streamlit website for recording stock purchases, tracking portfolio performance, and analyzing price trends. It uses pandas for CSV/data calculations, yfinance for online prices, and matplotlib for charts.

## Setup and run

Install the requirements in PowerShell:

```powershell
python -m pip install -r requirements.txt
```

Run the Streamlit website:

```powershell
python -m streamlit run app.py
```

To run the original terminal version instead:

```powershell
python main.py
```

In the terminal version, choose a numbered menu option and use **6** to exit.

## Project files

- `main.py` — terminal menu and user interaction.
- `portfolio.py` — add/remove positions, CSV load/save, and portfolio calculations.
- `analysis.py` — yfinance downloads, offline sample-price fallback, moving averages, returns, and trend signal.
- `charts.py` — matplotlib price, allocation, and profit/loss charts.
- `app.py` — Streamlit website with Dashboard, Add / Remove Stock, Trend Analysis, and Charts pages.
- `data/portfolio.csv` — your local saved portfolio; do not publish this file.
- `data/price_cache.csv` — your local last-known quotes; do not publish this file.
- `data/sample_prices.csv` — illustrative historical prices used only when Demo mode is enabled.
- `requirements.txt` — Python package dependencies.

The website shows INR and USD totals separately. Symbols ending in `.NS` use rupees; other symbols use dollars. The app does not convert between currencies.

## Menu features

1. Add a stock symbol, quantity, purchase price, and purchase date.
2. Remove all saved entries for a stock symbol.
3. View current price, invested amount, current value, profit/loss, and return percentage, plus portfolio totals.
4. Analyze 20-day and 50-day moving averages, recent daily returns, highest and lowest prices, and an Uptrend/Downtrend signal.
5. Show stock price/moving-average, allocation pie, and per-stock profit/loss charts.
6. Exit.

When adding a stock, quantity must be a positive whole number and buy price must be greater than zero. Enter the buy date as `YYYY-MM-DD`, `DD-MM-YYYY`, `DD/MM/YYYY`, or `DD MON YYYY` (for example, `2026-01-15` or `15 JAN 2026`). Dates after today are rejected, and accepted dates are saved as `YYYY-MM-DD`.

Prices use rupees (`₹`) for symbols ending in `.NS` and dollars (`$`) for other symbols. Portfolio totals are displayed separately by currency; the app does not convert between currencies.

Yahoo Finance is used for live prices. Sample data is used only when the Streamlit app's **Demo mode** toggle is enabled, and is labelled as demo data. The included sample prices are illustrative only, not live prices or investment advice. The offline sample CSV includes AAPL, AMZN, GOOGL, META, MSFT, NVDA, and TSLA.

The portfolio is saved locally in `data/portfolio.csv`; this and the local quote cache are ignored by Git because they may contain personal financial information. Back up your local holdings before editing the CSV manually.
