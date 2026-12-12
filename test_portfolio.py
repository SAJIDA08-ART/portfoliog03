"""Unit tests for portfolio calculations and currency handling."""

import pandas as pd
import unittest

import portfolio


class PortfolioTests(unittest.TestCase):
    def test_currency_follows_symbol_suffix(self) -> None:
        self.assertEqual(portfolio.currency_for_symbol("TCS.NS"), "INR")
        self.assertEqual(portfolio.currency_for_symbol("aapl"), "USD")


    def test_portfolio_profit_uses_only_priced_holdings(self) -> None:
        stocks = pd.DataFrame(
            [
                ["lot-1", "AAPL", 10, 100.0, "2026-01-01", "USD"],
                ["lot-2", "MNSD", 70, 400.0, "2026-01-01", "USD"],
            ],
            columns=portfolio.PORTFOLIO_COLUMNS,
        )
        calculated = portfolio.calculate_portfolio(
            stocks,
            {"AAPL": 120.0, "MNSD": None},
        )
        priced = calculated.dropna(subset=["Current Price"])
        unpriced = calculated[calculated["Current Price"].isna()]
        current, profit, percent = portfolio.portfolio_totals(calculated)
        self.assertEqual(current, 1200.0)
        self.assertEqual(profit, 200.0)
        self.assertEqual(percent, 20.0)
        self.assertEqual(priced["Invested Amount"].sum(), 1000.0)
        self.assertEqual(unpriced["Invested Amount"].sum(), 28000.0)


    def test_unpriced_profit_values_are_missing(self) -> None:
        stocks = pd.DataFrame(
            [["lot-1", "MNSD", 70, 400.0, "2026-01-01", "USD"]],
            columns=portfolio.PORTFOLIO_COLUMNS,
        )
        calculated = portfolio.calculate_portfolio(stocks, {"MNSD": None})
        self.assertTrue(pd.isna(calculated.iloc[0]["Current Value"]))
        self.assertTrue(pd.isna(calculated.iloc[0]["Profit/Loss"]))
        self.assertTrue(pd.isna(calculated.iloc[0]["Profit/Loss %"]))


if __name__ == "__main__":
    unittest.main()
