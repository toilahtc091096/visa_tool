import unittest
from datetime import date
from unittest import mock

from database.crud import admin_report


class ProfitPriceTest(unittest.TestCase):
    def test_before_november_same_for_every_house(self):
        for house in ("HAI", "PHONG", "TAI"):
            self.assertEqual(admin_report.profit_price(date(2026, 10, 1), house), {"revenue": 20, "cost": 14})

    def test_from_november(self):
        self.assertEqual(admin_report.profit_price(date(2026, 11, 1), "HAI"), {"revenue": 25, "cost": 15})
        self.assertEqual(admin_report.profit_price(date(2026, 11, 1), "hai"), {"revenue": 25, "cost": 15})
        self.assertEqual(admin_report.profit_price(date(2026, 12, 1), "PHONG"), {"revenue": 30, "cost": 15})
        self.assertEqual(admin_report.profit_price(date(2026, 11, 1), "TAI"), {"revenue": 30, "cost": 15})


class ProfitAdminTest(unittest.TestCase):
    def test_admin_cost_7k_lower(self):
        self.assertEqual(admin_report.profit_price(date(2026, 10, 1), "TAI", by_admin=True), {"revenue": 20, "cost": 7})
        self.assertEqual(admin_report.profit_price(date(2026, 11, 1), "HAI", by_admin=True), {"revenue": 25, "cost": 8})
        self.assertEqual(admin_report.profit_price(date(2026, 11, 1), "PHONG", by_admin=True), {"revenue": 30, "cost": 8})

    def test_summary_splits_admin_rows(self):
        rows = [{"month": date(2026, 11, 1), "house": "HAI", "by_admin": True, "n": 4},
                {"month": date(2026, 11, 1), "house": "HAI", "by_admin": False, "n": 6}]
        with mock.patch.object(admin_report, "_fetch_all", return_value=rows) as fetch:
            s = admin_report.profit_summary({})
        self.assertIn("UPPER(vr.staff_code) = %s", fetch.call_args[0][0])
        self.assertEqual(fetch.call_args[0][1][1], "ADMIN")
        self.assertEqual([r["profit"] for r in s["rows"]], [4 * 17, 6 * 10])
        self.assertTrue(s["rows"][0]["by_admin"])
        self.assertEqual(s["totals"]["profit"], 68 + 60)
        self.assertEqual(s["rules"]["admin_saving"], 7)


class ProfitSummaryTest(unittest.TestCase):
    def run_summary(self, rows, filters=None):
        calls = []

        def fake_fetch(sql, params):
            calls.append((sql, params))
            return rows

        with mock.patch.object(admin_report, "_fetch_all", side_effect=fake_fetch):
            return admin_report.profit_summary(filters or {}), calls

    def test_rows_and_totals(self):
        s, _ = self.run_summary([
            {"month": date(2026, 11, 1), "house": "HAI", "n": 10},
            {"month": date(2026, 11, 1), "house": "TAI", "n": 2},
            {"month": date(2026, 10, 1), "house": "HAI", "n": 5},
        ])
        self.assertEqual(s["rows"][0], {"month": "2026-11", "house": "HAI", "by_admin": False, "n": 10, "price_revenue": 25,
                                        "price_cost": 15, "price_profit": 10, "revenue": 250, "cost": 150, "profit": 100})
        self.assertEqual(s["rows"][1]["profit"], 2 * 15)
        self.assertEqual(s["rows"][2]["profit"], 5 * 6)
        self.assertEqual(s["totals"], {"n": 17, "revenue": 250 + 60 + 100, "cost": 150 + 30 + 70, "profit": 100 + 30 + 30})

    def test_only_date_and_house_filters(self):
        _, calls = self.run_summary([], {"date_from": "2026-10-01", "house": "hai", "staff": "X", "visa_code": "L"})
        sql, params = calls[0]
        self.assertNotIn("vr.staff_code = %s AND", sql)
        self.assertNotIn("X", params)
        self.assertNotIn("visa_type", sql)
        self.assertIn("HAI", params)

    def test_every_status_counts(self):
        _, calls = self.run_summary([], {"status": "approved"})
        self.assertNotIn("vr.status", calls[0][0])


if __name__ == "__main__":
    unittest.main()
