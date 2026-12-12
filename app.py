"""Streamlit website for the Stock Portfolio Tracker & Trend Analyzer."""

from datetime import date

import pandas as pd
import streamlit as st
import altair as alt

import analysis
import portfolio


SAMPLE_SYMBOLS = ["AAPL", "AMZN", "GOOGL", "META", "MSFT", "NVDA", "TSLA"]


def format_money(value: float, currency: str) -> str:
    """Format a numeric value with its currency symbol."""
    return f"{portfolio.currency_symbol(currency)}{value:,.2f}"


@st.cache_data(ttl=300, show_spinner=False)
def get_stock_history(symbol: str, demo_mode: bool) -> tuple[pd.DataFrame, str]:
    """Cache stock history for five minutes."""
    return analysis.get_stock_history(symbol, demo_mode=demo_mode)


def get_priced_portfolio(
    demo_mode: bool,
) -> tuple[pd.DataFrame, list[str], list[str], pd.DataFrame]:
    """Load holdings and attach live, cached, demo, or unavailable prices."""
    stocks = portfolio.load_portfolio()
    prices: dict[str, float | None] = {}
    price_dates: dict[str, str | None] = {}
    price_status: dict[str, str] = {}
    warnings: list[str] = []
    errors: list[str] = []
    cache = analysis.load_price_cache()

    for symbol in stocks["Symbol"].astype(str).str.upper().unique():
        try:
            history, source = get_stock_history(symbol, demo_mode)
            price = float(history["Close"].dropna().iloc[-1])
            prices[symbol] = price
            price_index = history["Close"].dropna().index[-1]
            price_date = str(price_index.date()) if hasattr(price_index, "date") else str(price_index)[:10]
            price_dates[symbol] = price_date
            if source == "Yahoo Finance":
                price_status[symbol] = "Live"
                analysis.save_cached_price(symbol, price, price_date)
            else:
                price_status[symbol] = "Demo sample"
                warnings.append(f"{symbol}: showing demo sample data.")
        except (RuntimeError, ValueError, OSError, IndexError):
            cached = cache[cache["Symbol"].astype(str).str.upper() == symbol]
            if not cached.empty:
                row = cached.iloc[-1]
                prices[symbol] = float(row["Price"])
                price_dates[symbol] = str(row["Price Date"])
                price_status[symbol] = "Cached"
                warnings.append(
                    f"{symbol}: live price unavailable; using cached price from {row['Price Date']}."
                )
            else:
                prices[symbol] = None
                price_dates[symbol] = None
                price_status[symbol] = "Price unavailable"
                errors.append(f"{symbol}: price unavailable.")

    calculated = portfolio.calculate_portfolio(stocks, prices, price_dates, price_status)
    unpriced = calculated[
        calculated["Current Price"].isna()
    ][["Lot ID", "Symbol", "Quantity", "Currency", "Price Status"]]
    return calculated, warnings, errors, unpriced


def show_dashboard(demo_mode: bool = False) -> None:
    """Show priced totals, unpriced holdings, and the full portfolio table."""
    st.title("Portfolio dashboard", icon=":material/dashboard:")
    st.caption("Holdings, invested value, and performance")
    try:
        stocks, warnings, errors, unpriced = get_priced_portfolio(demo_mode)
    except (OSError, ValueError) as error:
        st.error(f"Could not load the portfolio: {error}")
        return

    for message in warnings:
        st.warning(message)

    if stocks.empty:
        st.info("Your portfolio is empty. Add a stock from Manage portfolio.")
        return

    for currency, label in [("USD", "USD"), ("INR", "INR")]:
        currency_stocks = stocks[stocks["Currency"] == currency]
        if currency_stocks.empty:
            continue
        st.subheader(f"{label} portfolio")
        priced = currency_stocks.dropna(subset=["Current Price"])
        unpriced_currency = currency_stocks[currency_stocks["Current Price"].isna()]
        invested_all = float(currency_stocks["Invested Amount"].sum())
        priced_invested = float(priced["Invested Amount"].sum())
        unpriced_invested = float(unpriced_currency["Invested Amount"].sum())
        current_value = float(priced["Current Value"].sum()) if not priced.empty else 0.0
        profit_loss = float(priced["Profit/Loss"].sum()) if not priced.empty else 0.0

        columns = st.columns(4)
        columns[0].metric("Total invested", format_money(invested_all, currency), border=True)
        columns[1].metric("Invested in priced holdings", format_money(priced_invested, currency), border=True)
        columns[2].metric("Invested in unpriced holdings", format_money(unpriced_invested, currency), border=True)
        if priced.empty:
            columns[3].metric("Profit / loss", "Unavailable", border=True)
        else:
            percent = profit_loss / priced_invested * 100 if priced_invested else 0.0
            columns[3].metric(
                "Profit / loss",
                format_money(profit_loss, currency),
                f"{percent:+.2f}% on priced holdings",
                border=True,
            )

        st.caption(f"Current value: {format_money(current_value, currency)}")

    if not unpriced.empty:
        with st.container(border=True):
            st.subheader("Holdings with unavailable prices", icon=":material/error:")
            st.dataframe(unpriced, hide_index=True, width="stretch", alt="Holdings whose prices are unavailable")

    if errors:
        st.caption(" " + " ".join(errors))

    with st.container(border=True):
        st.subheader("All holdings", icon=":material/table_chart:")
        st.dataframe(
            portfolio.format_portfolio(stocks),
            width="stretch",
            hide_index=True,
            alt="All saved portfolio holdings and their current performance",
        )


def add_stock_form(demo_mode: bool) -> None:
    """Validate and save a stock, requiring a live or demo price before saving."""
    with st.form("add_stock_form", clear_on_submit=True):
        symbol = st.text_input("Stock symbol", placeholder="For example: AAPL or TCS.NS")
        quantity = st.number_input("Quantity", min_value=1, step=1, value=1)
        buy_price = st.number_input("Buy price per share", min_value=0.01, value=100.00, step=1.00)
        buy_date = st.date_input("Buy date", value=date.today(), max_value=date.today())
        submitted = st.form_submit_button("Add stock")

    if not submitted:
        return
    try:
        symbol = portfolio.normalize_symbol(symbol)
        quantity = portfolio.validate_quantity(quantity)
        buy_price = portfolio.validate_buy_price(buy_price)
        buy_date = portfolio.validate_buy_date(buy_date.isoformat())
        get_stock_history(symbol, demo_mode)
        stocks = portfolio.load_portfolio()
        updated = portfolio.add_stock(stocks, symbol, quantity, buy_price, buy_date)
        portfolio.save_portfolio(updated)
        st.success(f"Added {quantity} shares of {symbol}.")
        st.rerun()
    except (RuntimeError, ValueError, OSError) as error:
        st.warning(str(error) if not demo_mode else f"Could not validate {symbol}: {error}")


def edit_lot_form(demo_mode: bool) -> None:
    """Edit or remove an individual portfolio lot."""
    try:
        stocks = portfolio.load_portfolio()
    except (OSError, ValueError) as error:
        st.error(f"Could not load the portfolio: {error}")
        return
    if stocks.empty:
        st.info("There are no lots to edit or remove.")
        return

    lot_labels = {
        str(row["Lot ID"]): f"{row['Symbol']} | {row['Quantity']:g} shares | {row['Buy Date']}"
        for _, row in stocks.iterrows()
    }
    selected_id = st.selectbox("Select lot", list(lot_labels), format_func=lambda lot_id: lot_labels[lot_id])
    selected = stocks[stocks["Lot ID"].astype(str) == selected_id].iloc[0]

    with st.form("edit_lot_form"):
        symbol = st.text_input("Stock symbol", value=str(selected["Symbol"]))
        quantity = st.number_input("Quantity", min_value=1, step=1, value=int(selected["Quantity"]))
        buy_price = st.number_input("Buy price", min_value=0.01, value=float(selected["Buy Price"]), format="%.2f")
        buy_date = st.date_input(
            "Buy date",
            value=pd.Timestamp(str(selected["Buy Date"])).date(),
            max_value=date.today(),
        )
        confirmed = st.checkbox("I confirm this change")
        submitted = st.form_submit_button("Save changes")

    if submitted:
        if not confirmed:
            st.warning("Confirm the change before saving.")
        else:
            try:
                updated = portfolio.update_lot(
                    stocks,
                    selected_id,
                    symbol,
                    quantity,
                    buy_price,
                    buy_date.isoformat(),
                )
                get_stock_history(portfolio.normalize_symbol(symbol), demo_mode)
                portfolio.save_portfolio(updated)
                st.success("Lot updated.")
                st.rerun()
            except (RuntimeError, ValueError, OSError) as error:
                st.warning(str(error))

    st.markdown("**Remove this lot**")
    confirm_remove = st.checkbox("Confirm removal", key="confirm_remove")
    if st.button("Remove selected lot", type="secondary"):
        if not confirm_remove:
            st.warning("Confirm removal before deleting this lot.")
        else:
            try:
                updated, removed = portfolio.remove_lot(stocks, selected_id)
                if removed:
                    portfolio.save_portfolio(updated)
                    st.success("Lot removed.")
                    st.rerun()
            except (OSError, ValueError) as error:
                st.error(f"Could not remove the lot: {error}")


def show_add_remove_page(demo_mode: bool = False) -> None:
    """Display lot creation and individual lot management."""
    st.title("Manage portfolio", icon=":material/swap_vert:")
    st.caption("Add or maintain individual purchase lots")
    add_column, manage_column = st.columns(2)
    with add_column:
        with st.container(border=True):
            st.subheader("Add a stock", icon=":material/add:")
            add_stock_form(demo_mode)
    with manage_column:
        with st.container(border=True):
            st.subheader("Edit or remove a lot", icon=":material/edit:")
            edit_lot_form(demo_mode)


def show_trend_analysis(demo_mode: bool = False) -> None:
    """Show moving averages and a trend only when enough history exists."""
    st.title("Trend analysis", icon=":material/monitoring:")
    st.caption("Moving averages and recent momentum")
    try:
        stocks = portfolio.load_portfolio()
    except (OSError, ValueError) as error:
        st.error(f"Could not load the portfolio: {error}")
        return

    held_symbols = stocks["Symbol"].astype(str).str.upper().tolist() if not stocks.empty else []
    symbols = list(dict.fromkeys(held_symbols + SAMPLE_SYMBOLS))
    symbol = st.selectbox("Choose a stock", symbols)
    try:
        history, source = get_stock_history(symbol, demo_mode)
        results = analysis.analyze_trend(history)
    except (RuntimeError, ValueError, OSError) as error:
        st.error(f"Could not analyze {symbol}: {error}")
        return

    if source != "Yahoo Finance":
        st.warning("Showing demo sample data.")
    currency = "INR" if symbol.endswith(".NS") else "USD"

    metric_columns = st.columns(3)
    metric_columns[0].metric("Latest close", format_money(float(results["latest_price"]), currency), border=True)
    metric_columns[1].metric(
        "20-day moving average",
        format_money(float(results["sma_20"]), currency) if pd.notna(results["sma_20"]) else "Need 20 days",
        border=True,
    )
    metric_columns[2].metric(
        "50-day moving average",
        format_money(float(results["sma_50"]), currency) if pd.notna(results["sma_50"]) else "Need 50 days",
        border=True,
    )

    data_points = len(history.dropna())
    if data_points < 20:
        st.warning("Need at least 20 days of data.")
    elif data_points < 50:
        st.info("Trend unavailable. Need at least 50 days of data.")
    else:
        signal = str(results["signal"])
        st.badge(
            signal,
            icon=":material/trending_up:" if signal == "Uptrend" else ":material/trending_down:",
            color="green" if signal == "Uptrend" else "red",
        )

    trend_data = history.copy().sort_index()
    trend_data["20-day MA"] = trend_data["Close"].rolling(window=20).mean()
    trend_data["50-day MA"] = trend_data["Close"].rolling(window=50).mean()
    with st.container(border=True):
        st.subheader(f"{symbol} price history", icon=":material/show_chart:")
        st.line_chart(
            trend_data,
            y=["Close", "20-day MA", "50-day MA"],
            x_label="Date",
            y_label=f"Price ({portfolio.currency_symbol(currency)})",
            alt=f"{symbol} closing price and moving averages",
        )


def show_charts_page(demo_mode: bool = False) -> None:
    """Show statistical allocation and profit/loss charts for each currency."""
    st.title("Portfolio charts", icon=":material/pie_chart:")
    st.caption("Market value, allocation, and profit/loss by currency")
    try:
        stocks, warnings, errors, _ = get_priced_portfolio(demo_mode)
    except (OSError, ValueError) as error:
        st.error(f"Could not load the portfolio: {error}")
        return
    for message in warnings:
        st.warning(message)
    for message in errors:
        st.caption(message)

    priced = stocks.dropna(subset=["Current Price"])
    if priced.empty:
        st.info("Add a stock with an available price to see portfolio charts.")
        return

    for currency, label in [("USD", "USD"), ("INR", "INR")]:
        currency_stocks = priced[priced["Currency"] == currency]
        if currency_stocks.empty:
            continue
        st.subheader(f"{label} positions", icon=":material/account_balance:")

        market_value = float(currency_stocks["Current Value"].sum())
        invested_value = float(currency_stocks["Invested Amount"].sum())
        profit_loss_total = float(currency_stocks["Profit/Loss"].sum())
        return_percent = profit_loss_total / invested_value * 100 if invested_value else 0.0
        summary = st.columns(3)
        summary[0].metric("Market value", format_money(market_value, currency), border=True)
        summary[1].metric("Invested", format_money(invested_value, currency), border=True)
        summary[2].metric(
            "Profit / loss",
            format_money(profit_loss_total, currency),
            f"{return_percent:+.2f}%",
            border=True,
        )
        st.caption(f"{len(currency_stocks)} priced position{'s' if len(currency_stocks) != 1 else ''}")

        allocation_column, profit_loss_column = st.columns(2)
        with allocation_column:
            with st.container(border=True):
                st.markdown("**Portfolio allocation**")
                allocation = (
                    currency_stocks.groupby("Symbol", as_index=False)["Current Value"].sum()
                    .sort_values("Current Value", ascending=False)
                )
                allocation = allocation[allocation["Current Value"] > 0]
                if not allocation.empty:
                    allocation["Allocation %"] = (
                        allocation["Current Value"] / allocation["Current Value"].sum() * 100
                    )
                    donut = (
                        alt.Chart(allocation)
                        .mark_arc(innerRadius=72, outerRadius=145, stroke="#FFFFFF")
                        .encode(
                            theta=alt.Theta("Current Value:Q"),
                            color=alt.Color("Symbol:N", legend=alt.Legend(title="Stock")),
                            tooltip=[
                                alt.Tooltip("Symbol:N"),
                                alt.Tooltip("Current Value:Q", title="Market value", format=".2f"),
                                alt.Tooltip("Allocation %:Q", title="Allocation", format=".1f"),
                            ],
                        )
                        .properties(height=340)
                    )
                    st.altair_chart(
                        donut,
                        width="stretch",
                        alt=f"{label} portfolio allocation percentage by stock",
                    )
        with profit_loss_column:
            with st.container(border=True):
                st.markdown("**Profit / loss by stock**")
                profit_loss = (
                    currency_stocks.groupby("Symbol", as_index=False)["Profit/Loss"].sum()
                    .sort_values("Profit/Loss")
                )
                profit_loss["Result"] = profit_loss["Profit/Loss"].map(
                    lambda value: "Gain" if value >= 0 else "Loss"
                )
                bar = (
                    alt.Chart(profit_loss)
                    .mark_bar(height=28)
                    .encode(
                        x=alt.X(
                            "Profit/Loss:Q",
                            title=f"Profit / loss ({portfolio.currency_symbol(currency)})",
                            axis=alt.Axis(format="~s"),
                        ),
                        y=alt.Y("Symbol:N", title="Stock", sort="-x"),
                        color=alt.Color(
                            "Result:N",
                            scale=alt.Scale(domain=["Gain", "Loss"], range=["#16A34A", "#DC2626"]),
                            legend=alt.Legend(title="Result"),
                        ),
                        tooltip=[
                            alt.Tooltip("Symbol:N"),
                            alt.Tooltip("Profit/Loss:Q", title="Profit / loss", format=".2f"),
                            alt.Tooltip("Result:N"),
                        ],
                    )
                    .properties(height=340)
                )
                st.altair_chart(
                    bar,
                    width="stretch",
                    alt=f"{label} profit and loss by stock",
                )


def main() -> None:
    """Run the Streamlit app with the existing four-page navigation."""
    st.set_page_config(
        page_title="Stock Portfolio Tracker",
        page_icon=":material/finance:",
        layout="wide",
    )
    with st.sidebar:
        st.toggle(
            "Demo mode",
            key="demo_mode",
            help="Only use bundled sample prices while demo mode is enabled.",
        )
    demo_mode = bool(st.session_state.get("demo_mode", False))

    dashboard = st.Page(
        lambda: show_dashboard(demo_mode),
        title="Dashboard",
        icon=":material/dashboard:",
        default=True,
        url_path="",
    )
    manage = st.Page(
        lambda: show_add_remove_page(demo_mode),
        title="Manage portfolio",
        icon=":material/swap_vert:",
        url_path="manage-portfolio",
    )
    trends = st.Page(
        lambda: show_trend_analysis(demo_mode),
        title="Trend analysis",
        icon=":material/monitoring:",
        url_path="trend-analysis",
    )
    charts_page = st.Page(
        lambda: show_charts_page(demo_mode),
        title="Portfolio charts",
        icon=":material/pie_chart:",
        url_path="portfolio-charts",
    )
    st.navigation([dashboard, manage, trends, charts_page]).run()


if __name__ == "__main__":
    main()
