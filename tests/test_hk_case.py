"""hk/travel.py + hk/case_builder.py (docs/hk_spec.md HK-F4): job result + form + system ticket/hotel -> /run-hk body."""
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from hk import case_builder, jobs, run, travel
from hk import session as hs
from hk.models import RunHkRequest
from tests.test_hk_run import MOCK, ImmdFake, patch_side_effects
from tests.test_hk_session import Clock

ROOT = Path(__file__).resolve().parent.parent

FORM = {
    "applicant": {"phone": "0912345678", "email": "khach.mau@example.com", "marital": "B"},
    "job": {"customer_group": "employee"},
    "trip": {"entry_date": "01/03/2027", "days": 5, "journeys": "S", "tour": False, "itinerary": "",
             "previous_hk": [], "previous_visits": [], "companions": []},
}
PASSPORT = {"surname": "NGUYEN", "given_names": "VAN A", "sex": "M", "dob": "01/02/1990", "place_of_birth": "HA NOI",
            "nationality": "VNM", "passport_no": "C0000000", "passport_issue": "01/01/2024",
            "passport_expiry": "01/01/2034", "passport_place": "HA NOI"}
RESULT = [  # what n8n sends back for resources/hongkong/mock_case (no ticket / hotel in the folder)
    {"name": "passport.jpg", "kind": "passport", "by": "ai", "data": PASSPORT},
    {"name": "anh_the.png", "kind": "photo", "by": "prefix", "data": {}},
    {"name": "chu_ky.png", "kind": "signature", "by": "prefix", "data": {}},
    {"name": "cccd_truoc.jpg", "kind": "cccd_truoc", "by": "ai", "data": {"id_no": "001090000001"}},
    {"name": "cccd_sau.jpg", "kind": "cccd_sau", "by": "ai", "data": {"address_lines": ["SO 1 PHO MAU", "PHUONG MAU", "HA NOI"]}},
    {"name": "xn_cong_viec.pdf", "kind": "xn_cong_viec", "by": "prefix",
     "data": {"occupation": "COMPANY EMPLOYEE", "employer_name": "SAMPLE COMPANY LIMITED", "salary_vnd_avg": 25000000,
              "employer_address_lines": ["SO 2 DUONG MAU", "QUAN MAU", "HA NOI"]}},
    {"name": "xn_so_du.pdf", "kind": "xn_so_du", "by": "prefix", "data": {"balance_vnd": 200000000}},
    {"name": "visa_nhat.jpg", "kind": "visa_cu", "by": "ai", "data": {"trips": [{"country": "JAPAN", "entry_date": "10/01/2024"}]}},
]


def job(result=RESULT, form=FORM, status="done"):
    return {"job_id": "hk-abcd1234", "house": "HAI", "prefix": "hk_jobs/hk-abcd1234/", "status": status,
            "draft_json": {"form": form}, "result_json": {"files": result}}


# The flight number is random on every call (travel.random_flight): fixed here so the tests can compare.
_FIXED_FLIGHT = mock.patch("hk.travel.random_flight", new=lambda: ("9G530", "9G531"))


def setUpModule():
    _FIXED_FLIGHT.start()


def tearDownModule():
    _FIXED_FLIGHT.stop()


class TravelTest(unittest.TestCase):
    def test_random_flight_changes_per_call(self):
        with mock.patch.object(travel, "randbelow", side_effect=[215, 7]):
            first, second = _FIXED_FLIGHT.temp_original(), _FIXED_FLIGHT.temp_original()
        self.assertEqual(first, ("9G530", "9G531"))
        self.assertEqual(second, ("9G114", "9G115"))

    def test_trip_fields_follow_dates(self):
        t = travel.trip_fields("01/03/2027", 5)
        self.assertEqual(t["flight_arr"], "9G530 01/03/2027 08:55 HAN-HKG 11:55")
        self.assertEqual(t["flight_dep"], "9G531 05/03/2027 12:55 HKG-HAN 14:00")
        self.assertEqual(t["accommodation"], "HARBOUR GRAND KOWLOON")

    def test_suggest_entry_2_to_3_months(self):
        d = travel.suggest_entry(date(2026, 12, 15))
        self.assertTrue(60 <= (d - date(2026, 12, 15)).days <= 92, d)

    def test_system_files_are_pdfs(self):
        for kind in ("ve", "dat_phong"):
            self.assertTrue(travel.file_bytes(kind).startswith(b"%PDF"), kind)


class CaseBuilderTest(unittest.TestCase):
    def test_full_case_is_valid(self):
        out = case_builder.build(job())
        self.assertEqual(out["missing"], [])
        self.assertEqual(out["system_files"], ["ve", "dat_phong"])
        body = out["body"]
        RunHkRequest.model_validate(body)
        c = body["case"]
        self.assertEqual((body["r2_folder"], body["dry_run"]), ("hk_jobs/hk-abcd1234", True))
        self.assertEqual(c["applicant"]["address_lines"], ["SO 1 PHO MAU", "PHUONG MAU", "HA NOI"])
        self.assertEqual((c["job"]["deposit_vnd"], c["job"]["salary_vnd_avg"]), (200000000, 25000000))
        self.assertEqual(c["trip"]["previous_visits"], [{"date": "10/01/2024", "country": "JAPAN"}])
        self.assertEqual(c["trip"]["flight_dep"], "9G531 05/03/2027 12:55 HKG-HAN 14:00")
        kinds = {f["name"]: f["kind"] for f in c["files"]}
        self.assertEqual((kinds["ve_he_thong.pdf"], kinds["dat_phong_he_thong.pdf"]), ("ve", "dat_phong"))
        self.assertNotIn("chu_ky.png", kinds)
        self.assertEqual(c["signature"], {"name": "chu_ky.png"})
        self.assertTrue(any("KHÔNG Submit" in n for n in out["notes"]))

    def test_own_ticket_in_folder_is_kept(self):
        res = RESULT + [{"name": "ve.pdf", "kind": "ve", "by": "prefix", "data": {}}]
        out = case_builder.build(job(res))
        self.assertEqual(out["system_files"], ["dat_phong"])

    def test_missing_is_listed_by_name(self):
        res = [f for f in RESULT if not f["kind"].startswith("cccd") and f["kind"] != "signature"]
        res[0] = {**res[0], "data": {**PASSPORT, "dob": ""}}
        form = {**FORM, "applicant": {"phone": "", "email": "x@y.zz", "marital": "B"}}
        out = case_builder.build(job(res, form))
        for label in ("Ngày sinh (hộ chiếu)", "Địa chỉ thường trú (CCCD mặt sau)", "Số điện thoại khách", "Chữ ký khách (chu_ky)"):
            self.assertIn(label, out["missing"])

    def test_companion_from_cv_passport(self):
        res = RESULT + [{"name": "cv_b.jpg", "kind": "cv", "by": "prefix",
                         "data": {"surname": "TRAN", "given_names": "THI B", "sex": "F", "dob": "02/03/1992"}}]
        form = {**FORM, "trip": {**FORM["trip"], "companions": [{"file": "cv_b.jpg", "relation": "FRIEND"}]}}
        c = case_builder.build(job(res, form))["body"]["case"]
        self.assertEqual(c["trip"]["companions"][0]["surname"], "TRAN")

    def test_leave_request_dates_win(self):
        leave = {"name": "IMG_9.jpg", "kind": "don_nghi", "by": "ai",
                 "data": {"leave_from": "21/03/2027", "leave_to": "24/03/2027", "days": 4, "position": "SALES"}}
        out = case_builder.build(job(RESULT + [leave]), today=date(2026, 12, 15))
        t = out["body"]["case"]["trip"]
        self.assertEqual((t["entry_date"], t["days"]), ("21/03/2027", 4))
        self.assertEqual(t["flight_dep"], "9G531 24/03/2027 12:55 HKG-HAN 14:00")
        self.assertTrue(any("đơn xin nghỉ" in n for n in out["notes"]))
        self.assertIn("run_hk_hk-abcd1234.json", out["curl"])
        self.assertEqual(out["missing"], [])
        past = case_builder.build(job(RESULT + [leave]), today=date(2027, 3, 21))
        self.assertIn("Đơn xin nghỉ: ngày đi 21/03/2027 đã qua", past["missing"])
        self.assertEqual(run.file_type_of("don_nghi"), "INCOME_DOC_PROOF")

    def test_leave_without_dates_keeps_form_dates(self):
        leave = {"name": "don_nghi.pdf", "kind": "don_nghi", "by": "prefix", "data": {"leave_from": "", "days": 0}}
        out = case_builder.build(job(RESULT + [leave]))
        self.assertEqual(out["body"]["case"]["trip"]["entry_date"], "01/03/2027")
        self.assertTrue(any("không đọc được ngày" in n for n in out["notes"]))

    def test_history_from_old_visas(self):
        visas = [
            {"name": "visa_1.jpg", "kind": "visa_cu", "by": "ai", "data": {"trips": [
                {"country": "HONG KONG", "entry_date": "05/05/2025"}, {"country": "JAPAN", "entry_date": "10/01/2024"},
                {"country": "JAPAN", "entry_date": "10/01/2024"},                       # same stamp read twice
                {"country": "THAILAND", "entry_date": "01/06/2022"},                    # > 36 months
                {"country": "KOREA", "entry_date": "01/01/2027"}]}},                    # future
            {"name": "dau_2.jpg", "kind": "dau_xnc", "by": "ai", "data": {"trips": [
                {"country": "SINGAPORE", "entry_date": "02/02/2025"}, {"country": "TAIWAN", "entry_date": "03/03/2025"},
                {"country": "CHINA", "entry_date": "04/04/2026"}, {"country": "ATLANTIS", "entry_date": "05/05/2026"}]}},
            {"name": "visa_unused.jpg", "kind": "visa_cu", "by": "ai", "data": {"trips": [], "visas": [{"country": "USA"}]}},
        ]
        res = [f for f in RESULT if f["kind"] != "visa_cu"] + visas
        out = case_builder.build(job(res), today=date(2026, 12, 15))
        t, notes = out["body"]["case"]["trip"], " | ".join(out["notes"])
        self.assertEqual(t["previous_hk"], [{"date": "05/05/2025", "purpose": "VISIT"}])
        self.assertEqual([v["country"] for v in t["previous_visits"]], ["CHINA", "TAIWAN", "SINGAPORE"])   # newest 3
        for part in ("THAILAND 01/06/2022 quá 36 tháng", "KOREA 01/01/2027 sau hôm nay", "ATLANTIS không có trong danh sách ImmD",
                     "Đọc được 4 chuyến nước khác", "visa_unused.jpg: không khớp chuyến"):
            self.assertIn(part, notes)
        files = {f["name"]: f for f in out["body"]["case"]["files"]}
        self.assertEqual(files["dau_2.jpg"]["visit_index"], 1)
        self.assertEqual(files["visa_1.jpg"]["kind"], "khac")          # its JAPAN trip is not among the newest 3
        self.assertEqual(files["visa_unused.jpg"]["kind"], "khac")
        self.assertEqual(out["missing"], [])

    def test_history_typed_on_form_wins(self):
        form = {**FORM, "trip": {**FORM["trip"], "previous_visits": [{"date": "01/01/2025", "country": "JAPAN"}]}}
        out = case_builder.build(job(RESULT, form), today=date(2026, 12, 15))
        self.assertEqual(out["body"]["case"]["trip"]["previous_visits"], [{"date": "01/01/2025", "country": "JAPAN"}])
        self.assertTrue(any("Form đã khai chuyến nước khác" in n for n in out["notes"]))
        self.assertEqual({f["name"]: f.get("visit_index") for f in out["body"]["case"]["files"]}["visa_nhat.jpg"], 1)

    def test_job_not_done(self):
        with self.assertRaises(jobs.HkJobError):
            case_builder.build(job(status="classifying"))


class CaseDryRunTest(unittest.TestCase):
    """The built body goes through the real /run-hk dry run (files from a local copy of the job folder)."""

    def setUp(self):
        self.store = hs.HkSessionStore(client_factory=ImmdFake, clock=Clock())
        for x in (mock.patch.object(hs, "log_event"), mock.patch.object(run, "log_event"),
                  mock.patch.object(self.store, "_ensure_keeper")):
            x.start()
            self.addCleanup(x.stop)
        patch_side_effects(self)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "resources" / "hongkong")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        for f in MOCK.iterdir():
            if f.suffix in (".jpg", ".png", ".pdf"):
                shutil.copy(f, self.folder / f.name)
        for kind, name in travel.CASE_FILE.items():
            (self.folder / name).write_bytes(travel.file_bytes(kind))

    def test_dry_run_fills_flights_and_hotel(self):
        body = case_builder.build(job())["body"]
        body.pop("r2_folder")
        body["local_folder"] = self.folder.relative_to(ROOT).as_posix()
        r = run.run(RunHkRequest.model_validate(body), self.store)
        form = r["body"]["form1003A"]
        self.assertIn("9G530", form["flightInfoArr"])
        self.assertIn("9G531", form["flightInfoDep"])
        ups = {u["name"]: u["file_type"] for u in r["uploads"]}
        self.assertEqual(ups["ve_he_thong.pdf"], "TRANSPORT_ARRANGE")      # + hotel + itinerary, merged
        self.assertNotIn("dat_phong_he_thong.pdf", ups)
        self.assertNotIn("lich_trinh.pdf", ups)
        self.assertEqual(list(ups.values()).count("OTHER"), 2)                   # only the 2 CCCD sides
        self.assertIn("HARBOUR GRAND KOWLOON", r["itinerary"]["summary"].upper())
        self.assertEqual((form["selectedvalueVisit"], form["visitCountries1"], form["visitYear1"]), ("1", "JPN", "2024"))
        self.assertEqual(ups["visa_nhat.jpg"], "VISIT_DOC_PROOF_1")


if __name__ == "__main__":
    unittest.main()
