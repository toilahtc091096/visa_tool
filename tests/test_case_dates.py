"""Dates of the /run body: AI may write "9 TH MAY 1955", COVA needs yyyy-mm-dd."""

import unittest

from main import build_case
from utils.date_util import to_iso_date

CASES = [
    ("9 TH MAY 1955", "1955-05-09"),
    ("9TH MAY 1955", "1955-05-09"),
    ("09 MAY 1955", "1955-05-09"),
    ("09 MAY/MAI 1955", "1955-05-09"),
    ("09MAY1955", "1955-05-09"),
    ("09-May-1955", "1955-05-09"),
    ("May 9th, 1955", "1955-05-09"),
    ("9th of May, 1955", "1955-05-09"),
    ("09 5月/MAY 1955", "1955-05-09"),
    ("1 ST JANUARY 1960", "1960-01-01"),
    ("22 ND AUGUST 1960", "1960-08-22"),
    ("3 RD SEPT. 1960", "1960-09-03"),
    ("ngày 9 tháng 5 năm 1955", "1955-05-09"),
    ("Ngày 09 tháng 05 năm 1955.", "1955-05-09"),
    ("9 Th5 1955", "1955-05-09"),
    ("tháng 5 năm 1955", "1955-05-01"),
    ("1955年5月9日", "1955-05-09"),
    ("1955 年 5 月 9 日", "1955-05-09"),
    ("2026年9月", "2026-09-01"),
    ("09/05/1955", "1955-05-09"),
    ("9.5.1955", "1955-05-09"),
    ("09 05 1955", "1955-05-09"),
    ("09 / 05 / 1955", "1955-05-09"),
    ("1955-05-09", "1955-05-09"),
    ("1955/5/9", "1955-05-09"),
    ("19550509", "1955-05-09"),
    ("1955-05-09T00:00:00.000Z", "1955-05-09"),
    ("05/1955", "1955-05-01"),
    ("1955", "1955-01-01"),
    ("1979-00-00", "1979-01-01"),
    ("00/00/1979", "1979-01-01"),
    ("MAY 1955", "1955-05-01"),
    ("1955 MAY 9", "1955-05-09"),
    ("31/02/2000", ""),
    ("05/25/1955", ""),
    ("29/02/2024", "2024-02-29"),
    ("29/02/2023", ""),
    ("", ""),
    ("N/A", ""),
    ("present", ""),
    ("12 HOANG MAI 1955", ""),
]


class ToIsoDateTest(unittest.TestCase):
    def test_formats(self):
        for raw, expected in CASES:
            with self.subTest(raw=raw):
                self.assertEqual(to_iso_date(raw), expected)


class BuildCaseDatesTest(unittest.TestCase):
    def test_every_date_field(self):
        raw = "9 TH MAY 1955"
        keys = [
            "fatherBirthDate", "motherBirthDate", "birthday", "old_issueDate",
            "residence_issueDate", "inviterBirth", "arrivalDate", "departureDate",
            "work_from", "work_to",
        ]
        passengers = [{"name": "A", "birth_date_dd_mm_yyyy": raw, "expired_day_dd_mm_yyyy": "2030-01-02"}]
        case = build_case(
            {**{k: raw for k in keys}, "children": [{"childBirthDate": raw}], "passengers": passengers}
        )
        for key in [*keys, "childBirthDate"]:
            self.assertEqual(case[key], "1955-05-09", key)
        self.assertEqual(case["children"][0]["childBirthDate"], "1955-05-09")
        self.assertEqual(case["passengers"][0]["birth_date_dd_mm_yyyy"], "09.05.1955")
        self.assertEqual(case["passengers"][0]["expired_day_dd_mm_yyyy"], "02.01.2030")
        self.assertEqual(passengers[0]["birth_date_dd_mm_yyyy"], raw)  # input not changed

    def test_other_values_stay(self):
        case = build_case({"fatherBirthDate": "", "motherBirthDate": "unknown", "work_from": "2024-05"})
        self.assertEqual(
            [case["fatherBirthDate"], case["motherBirthDate"], case["work_from"]],
            ["", "unknown", "2024-05"],
        )


if __name__ == "__main__":
    unittest.main()
