import copy
import io
import json
import os
import sys
import tempfile
import types
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from PIL import Image

from hk import form_builder, images, itinerary, run
from hk import session as hs
from hk.models import HkCase, RunHkRequest
from tests.test_hk_session import Clock, FakeClient

ROOT = Path(__file__).resolve().parent.parent
MOCK = ROOT / "resources" / "hongkong" / "mock_case"


def mock_body(**over):
    body = json.loads((MOCK / "run_hk_local_dry.json").read_text(encoding="utf-8"))
    body.update(over)
    return body


class ImmdFake(FakeClient):
    """FakeClient that can also upload and save."""

    def __init__(self, fail_at=""):
        super().__init__()
        self.fail_at = fail_at
        self.uploads, self.drawn, self.signed, self.saved = [], None, None, None

    def upload_file(self, trn, alt_trn, *, filename, data, file_type, slot_id, max_files):
        if self.fail_at == "upload" and self.uploads:
            raise run.ImmdError("upload", "boom")
        self.uploads.append((file_type, filename, slot_id, max_files))
        return {"fullFilename": f"{file_type}#1APP1#{filename}", "filename": filename, "thumb": "T",
                "filesize": len(data), "docType": file_type}

    def draw_form_a(self, body):
        if self.fail_at == "draw":
            raise run.ImmdError("drawFormA", "bad")
        self.drawn = body
        return {"status": 0}

    def signing_form_a(self, body):
        self.signed = body
        out = copy.deepcopy(body)
        out["form1003A"]["ern"] = "E1"
        out["applicationInfo"]["applicantForm1"] = "E1"
        return out

    def save_case(self, body):
        self.saved = body
        return {**body, "refNo": "100000001", "saveExpiredOn": "20270101",
                "applicationInfo": {**body["applicationInfo"], "ern": "E2", "notificationEmail": "khach.mau@example.com"}}


class FormBuilderTest(unittest.TestCase):
    def setUp(self):
        self.case = HkCase.model_validate(mock_body()["case"])

    def test_values_like_the_har(self):
        body = form_builder.build_draw_body(self.case, "1" * 16, "2" * 16, [], today=date(2026, 12, 15))
        f = body["form1003A"]
        self.assertEqual((f["engGivenName"], f["engSurName"]), ("NGUYEN, VAN A", ""))
        self.assertEqual((f["dobDay"], f["dobMonth"], f["dobYear"]), ("01", "02", "1990"))
        self.assertEqual((f["residenceYear"], f["residenceMonth"]), ("36", "10"))
        self.assertEqual((f["contactNoCtryCd"], f["contactNo"]), ("84", "912345678"))
        self.assertEqual((f["monthSalary"], f["deposit"]), ("7420", "59350"))
        self.assertEqual((f["visitCountries1"], f["selectedvalueVisit"]), ("JPN", "1"))
        self.assertEqual((f["proposedDuration"], f["dtDeclared"]), ("05", "15-12-2026"))
        self.assertEqual(f["presentAddress"]["addrDisplay"], "SO 1 PHO MAUPHUONG MAUHA NOI")
        self.assertEqual(f["email"], "khach.mau@example.com")
        self.assertEqual(body["applicationInfo"]["trn"], "1" * 16)
        self.assertLessEqual(len(f["leisureItineraryInfo"]), 300)

    def test_errors_listed(self):
        data = mock_body()["case"]
        data["trip"]["previous_visits"] = [{"date": "01/01/2024", "country": "ATLANTIS"}]
        data["applicant"]["place_of_birth"] = "X" * 50
        with self.assertRaises(form_builder.FormError) as cm:
            form_builder.build_draw_body(HkCase.model_validate(data), "1", "2", [])
        text = " | ".join(cm.exception.errors)
        self.assertIn("ATLANTIS", text)
        self.assertIn("placeOfBirth", text)

    def test_helpers(self):
        self.assertEqual(form_builder.to_hkd(None), "")
        self.assertEqual(form_builder.to_hkd(33_700_000, 3370), "10000")
        self.assertEqual(form_builder.phone_digits("+84 912-345-678"), "912345678")
        self.assertEqual(form_builder.years_months(date(1990, 2, 1), date(2026, 1, 31)), ("35", "11"))
        warn = form_builder.warnings_for(self.case, today=date(2026, 12, 15))
        self.assertEqual(warn, [])


class ImagesTest(unittest.TestCase):
    def test_photo_and_signature_shapes(self):
        photo = Image.open(io.BytesIO(images.photo_jpeg((MOCK / "anh_the.png").read_bytes())))
        self.assertEqual((photo.format, photo.size), ("JPEG", (1200, 1600)))
        sig = Image.open(io.BytesIO(images.signature_png((MOCK / "chu_ky.png").read_bytes())))
        self.assertEqual((sig.format, sig.size), ("PNG", (500, 300)))
        blank = io.BytesIO()
        Image.new("RGB", (100, 50), "white").save(blank, "PNG")
        with self.assertRaises(ValueError):
            images.signature_png(blank.getvalue())


def _one_page_pdf(text="itinerary"):
    import fitz
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def patch_side_effects(test):
    """No Word, no DB, no files outside a temp dir. Returns the finish_run mock."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    db = mock.MagicMock(return_value=7)
    for x in (mock.patch.object(run.itinerary, "render_pdf", return_value=_one_page_pdf()),
              mock.patch.object(run.travel, "render", side_effect=lambda kind, case, output_dir=None: _one_page_pdf(kind.upper())),
              mock.patch.object(run.hk_application, "finish_run", db),
              mock.patch.object(run.address, "find_hotel", return_value=None),     # no network in tests
              mock.patch.object(run, "OUTPUT_ROOT", Path(tmp.name))):
        x.start()
        test.addCleanup(x.stop)
    return db


def _jpeg_bytes():
    out = io.BytesIO()
    Image.new("RGB", (300, 200), "navy").save(out, "JPEG")         # not white: a blank page would be dropped
    return out.getvalue()


class ItineraryTest(unittest.TestCase):
    def setUp(self):
        self.case = HkCase.model_validate(mock_body()["case"])

    def with_trip(self, **trip):
        return self.case.model_copy(update={"trip": self.case.trip.model_copy(update=trip)})

    def test_days_follow_trip_length(self):
        for days in (1, 2, 3, 5, 7, 12):
            p = itinerary.plan(self.with_trip(days=days))
            self.assertEqual(len(p["days"]), days)
            self.assertIn("DAY 1:", p["days"][0]["title"])
            self.assertIn("Fly back", p["days"][-1]["lines"][-1]["text"])
            self.assertTrue(all(d["lines"] for d in p["days"]))
        p = itinerary.plan(self.with_trip(days=5))
        self.assertEqual((p["title"], p["date_range"]), ("5 DAYS 4 NIGHTS", "01/03/2027 to 05/03/2027"))
        self.assertIn("Sample Hotel", p["days"][0]["lines"][1]["text"])

    def test_flight_times_and_home_city(self):
        c = self.with_trip(flight_arr="9G530 01/03/2027 08:55 HAN-HKG 11:55", flight_dep="9G531 05/03/2027 12:55 HKG-HAN 14:00")
        p = itinerary.plan(c)
        self.assertEqual(p["outbound"], "9G530, 01/03/2027, 08:55 (HAN) to 11:55 (HKG)")
        self.assertEqual(p["return_flight"], "9G531, 05/03/2027, 12:55 (HKG) to 14:00 (HAN)")
        self.assertEqual(p["days"][0]["title"], "DAY 1: HANOI - HONG KONG")
        self.assertEqual(p["days"][-1]["lines"][-1]["label"], "12:55")

    def test_summary_fits_the_form(self):
        for days in (1, 3, 5, 7, 30):
            text = itinerary.summary(self.with_trip(days=days))
            self.assertLessEqual(len(text), 300)
            self.assertIn("XX101", text)
        self.assertIn("Day 2:", itinerary.summary(self.with_trip(days=5)))
        self.assertEqual(itinerary.summary(self.with_trip(itinerary="Own text")), "Own text")
        self.assertEqual(form_builder.itinerary_text(self.case), itinerary.summary(self.case))

    def test_docx_renders_from_template(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as tmp:
            out = itinerary.render_docx(self.with_trip(days=4), Path(tmp) / "x.docx")
            paras = [(p.style.name, p.text) for p in Document(str(out)).paragraphs if p.text.strip()]
        self.assertEqual(paras[0], ("Heading 1", "HONG KONG ITINERARY: 4 DAYS 3 NIGHTS"))
        self.assertEqual([t for st, t in paras if st.startswith("Heading 2")][-1], "DAY 4: HONG KONG - HANOI")
        self.assertFalse(any("{" in t for _, t in paras))


class RunTest(unittest.TestCase):
    def setUp(self):
        self.fake = ImmdFake()
        self.store = hs.HkSessionStore(client_factory=lambda: self.fake, clock=Clock())
        p = [mock.patch.object(hs, "log_event"), mock.patch.object(run, "log_event"),
             mock.patch.object(self.store, "_ensure_keeper")]
        for x in p:
            x.start()
            self.addCleanup(x.stop)
        self.db = patch_side_effects(self)

    def ready_session(self):
        sid = self.store.start("bao")["session_id"]
        self.store.submit_captcha(sid, "bao", "AB12")
        return sid

    def test_dry_run_sends_nothing(self):
        r = run.run(RunHkRequest.model_validate(mock_body()), self.store)
        self.assertTrue(r["dry_run"])
        types_ = [u["file_type"] for u in r["uploads"]]
        self.assertEqual(types_, ["TRAVEL_DOC", "INCOME_DOC_PROOF", "DEPOSIT_DOC_PROOF", "VISIT_DOC_PROOF_1",
                                  "TRANSPORT_ARRANGE", "OTHER", "OTHER", "PHOTO"])
        # ticket + hotel + itinerary: one PDF in the ticket slot, nothing of them in OTHER
        travel = r["uploads"][4]
        self.assertEqual((travel["name"], travel["kind"]), ("ve.pdf", "ve"))
        self.assertNotIn("dat_phong.pdf", [u["name"] for u in r["uploads"]])
        self.assertNotIn("lich_trinh.pdf", [u["name"] for u in r["uploads"]])
        self.assertEqual(self.fake.uploads, [])
        self.assertIn("PNG base64", r["body"]["form1003A"]["signature"])
        self.assertEqual(r["body"]["form1003A"]["leisureItineraryInfo"], r["itinerary"]["summary"])
        self.assertTrue((run.OUTPUT_ROOT / "C0000000" / "lich_trinh.pdf").is_file())
        self.db.assert_not_called()

    def test_case_with_own_itinerary_file_gets_no_generated_one(self):
        body = mock_body()
        body["case"]["files"] = [{**f, "kind": "lich_trinh"} if f["name"] == "dat_phong.pdf" else f
                                 for f in body["case"]["files"]]
        body["case"]["files"].append({"name": "ve.pdf", "kind": "dat_phong"})
        r = run.run(RunHkRequest.model_validate(body), self.store)
        self.assertNotIn("lich_trinh.pdf", [u["name"] for u in r["uploads"]])
        run.itinerary.render_pdf.assert_not_called()

    def system_travel_body(self):
        """Body like case_builder makes it: ticket + hotel listed under the system's names, not in the folder."""
        body = mock_body()
        body["case"]["files"] = [f for f in body["case"]["files"] if f["kind"] not in ("ve", "dat_phong")]
        body["case"]["files"] += [{"name": "ve_he_thong.pdf", "kind": "ve"}, {"name": "dat_phong_he_thong.pdf", "kind": "dat_phong"}]
        return body

    def test_ticket_and_hotel_made_from_body_and_merged_with_itinerary(self):
        import fitz
        body = self.system_travel_body()
        with mock.patch.object(run, "fetch_files", wraps=run.fetch_files) as fetch:
            r = run.run(RunHkRequest.model_validate(body), self.store)
        self.assertEqual([c.args[0] for c in run.travel.render.call_args_list], ["ve", "dat_phong"])
        case = run.travel.render.call_args_list[0].args[1]
        self.assertEqual(case["trip"]["entry_date"], body["case"]["trip"]["entry_date"])
        self.assertTrue(fetch.called)
        names = [u["name"] for u in r["uploads"]]
        self.assertIn("ve_he_thong.pdf", names)
        self.assertNotIn("dat_phong_he_thong.pdf", names)
        # one PDF in the ticket slot: ticket, hotel, itinerary
        blobs = run.fetch_files(RunHkRequest.model_validate(body))
        self.assertNotIn("ve_he_thong.pdf", blobs)                     # never fetched from the folder / R2
        c = run.add_travel(HkCase.model_validate(body["case"]), blobs)
        c, _ = run.add_itinerary(c, blobs)
        ticket = next(u for u in run.plan_uploads(c, blobs) if u.kind == "ve")
        doc = fitz.open(stream=ticket.data, filetype="pdf")
        self.assertEqual([p.get_text().strip() for p in doc], ["VE", "DAT_PHONG", "itinerary"])
        self.assertEqual(ticket.file_type, "TRANSPORT_ARRANGE")

    def test_real_run_uploads_generated_travel_pdf_in_ticket_slot(self):
        body = self.system_travel_body()
        body.update(dry_run=False, session_id=self.ready_session())
        run.run(RunHkRequest.model_validate(body), self.store)
        self.assertIn(("TRANSPORT_ARRANGE", "ve_he_thong.pdf", 4, 5), self.fake.uploads)
        self.assertNotIn("dat_phong_he_thong.pdf", [u[1] for u in self.fake.uploads])

    def test_customer_ticket_kept_and_missing_flights_reported(self):
        run.run(RunHkRequest.model_validate(mock_body()), self.store)       # ve.pdf / dat_phong.pdf of the customer
        run.travel.render.assert_not_called()
        body = self.system_travel_body()
        run.travel.render.side_effect = lambda kind, case, output_dir=None: None
        with self.assertRaises(run.RunHkError) as cm:
            run.run(RunHkRequest.model_validate(body), self.store)
        self.assertIn("chuyến bay", cm.exception.message)

    def test_merge_travel_pages_in_order(self):
        import fitz
        pdf = run.merge_pdf([("ve.pdf", _one_page_pdf("TICKET")), ("phong.jpg", _jpeg_bytes()), ("lt.pdf", _one_page_pdf("PLAN"))])
        doc = fitz.open(stream=pdf, filetype="pdf")
        self.assertEqual(doc.page_count, 3)
        self.assertIn("TICKET", doc[0].get_text())
        self.assertIn("PLAN", doc[2].get_text())
        # blank pages (Word's empty last page) are left out; a page with only a picture / drawing is kept
        blank = fitz.open()
        blank.new_page()
        drawn = blank.new_page()
        drawn.draw_rect(fitz.Rect(50, 50, 400, 400), color=(0, 0, 0), fill=(0, 0, 0))
        blank.new_page()
        doc = fitz.open(stream=run.merge_pdf([("ve.pdf", _one_page_pdf("TICKET")), ("b.pdf", blank.tobytes()),
                                              ("lt.pdf", _one_page_pdf("PLAN"))]), filetype="pdf")
        self.assertEqual(doc.page_count, 3)
        self.assertIn("PLAN", doc[2].get_text())
        only_blank = fitz.open()
        only_blank.new_page()
        self.assertEqual(fitz.open(stream=run.merge_pdf([("b.pdf", only_blank.tobytes())]), filetype="pdf").page_count, 1)
        errors = []
        ups = [run.Upload("ve.pdf", "ve", "TRANSPORT_ARRANGE", _one_page_pdf()),
               run.Upload("dp.pdf", "dat_phong", "OTHER", b"not a pdf")]
        self.assertEqual(run.merge_travel(ups, errors), ups)                 # broken file: listed, nothing merged
        self.assertIn("Không gộp được", errors[0])
        only_ve = [run.Upload("ve.pdf", "ve", "TRANSPORT_ARRANGE", b"x")]
        self.assertEqual(run.merge_travel(only_ve, []), only_ve)

    def test_missing_files_are_listed(self):
        body = mock_body()
        body["case"]["files"] = [f for f in body["case"]["files"] if f["kind"] not in ("passport", "xn_so_du")]
        with self.assertRaises(run.RunHkError) as cm:
            run.run(RunHkRequest.model_validate(body), self.store)
        text = " | ".join(cm.exception.errors)
        self.assertIn("hộ chiếu", text)          # a missing ticket is made from the body (add_travel)
        self.assertIn("tài chính", text)

    def test_local_folder_must_stay_in_resources_hongkong(self):
        with self.assertRaises(run.RunHkError):
            run.run(RunHkRequest.model_validate(mock_body(local_folder="resources/hongkong/../../tests")), self.store)

    def test_real_run_saves_and_closes_session(self):
        sid = self.ready_session()
        r = run.run(RunHkRequest.model_validate(mock_body(session_id=sid, dry_run=False)), self.store)
        self.assertEqual((r["ref_no"], r["trn"], r["ern"]), ("100000001", "1" * 16, "E2"))
        self.assertEqual(len(self.fake.uploads), 8)          # ve + phong + lich trinh = 1 file
        self.assertEqual(self.fake.uploads[0], ("TRAVEL_DOC", "passport.jpg", 3, 5))
        self.assertEqual(self.fake.uploads[-1], ("PHOTO", "anh_the.jpg", 1, 1))
        self.assertEqual(len(self.fake.drawn["form1003A"]["suppDocList"]), 8)
        self.assertNotIn("signature", self.fake.drawn["form1003A"])
        self.assertTrue(self.fake.signed["form1003A"]["signature"])
        self.assertTrue(self.fake.saved["applicationInfo"]["readyToSave"])
        self.assertTrue(self.fake.saved["applicationInfo"]["newReference"])
        self.assertEqual(self.fake.released, 1)
        self.assertIsNone(self.store.peek(sid))
        row = self.db.call_args.args[0]
        self.assertEqual((row["status"], row["ref_no"], row["passport_no"], row["created_by"], row["ern"]),
                         ("saved", "100000001", "C0000000", "bao", "E2"))
        self.assertEqual(row["full_name"], "NGUYEN, VAN A")
        self.assertNotIn("base64", json.dumps(row["payload_json"]))
        self.assertEqual(r["db_id"], 7)

    def test_db_failure_keeps_the_ref_no(self):
        sid = self.ready_session()
        self.db.side_effect = RuntimeError("db down")
        r = run.run(RunHkRequest.model_validate(mock_body(session_id=sid, dry_run=False)), self.store)
        self.assertEqual(r["ref_no"], "100000001")
        self.assertIsNone(r["db_id"])
        self.assertTrue(any("hk_applications" in w for w in r["warnings"]))

    def test_real_run_needs_captcha_first(self):
        sid = self.store.start("bao")["session_id"]
        with self.assertRaises(hs.HkSessionError):
            run.run(RunHkRequest.model_validate(mock_body(session_id=sid, dry_run=False)), self.store)

    def test_failure_on_first_upload_keeps_session(self):
        sid = self.ready_session()
        self.fake.fail_at = "upload"
        self.fake.uploads = [("x", "y", 0, 0)]       # ImmdFake fails once it has an upload: the first one fails
        with self.assertRaises(run.RunHkError) as cm:
            run.run(RunHkRequest.model_validate(mock_body(session_id=sid, dry_run=False)), self.store)
        self.assertEqual(cm.exception.step, "upload")
        self.assertEqual(self.store.peek(sid).state, hs.STATE_READY)     # nothing on ImmD yet: can run again

    def test_failure_after_upload_closes_session(self):
        sid = self.ready_session()
        self.fake.fail_at = "draw"
        with self.assertRaises(run.RunHkError) as cm:
            run.run(RunHkRequest.model_validate(mock_body(session_id=sid, dry_run=False)), self.store)
        self.assertEqual((cm.exception.status, cm.exception.step), (502, "drawFormA"))
        self.assertIsNone(self.store.peek(sid))
        row = self.db.call_args.args[0]
        self.assertEqual((row["status"], row.get("ref_no", "")), ("error", ""))
        self.assertIn("drawFormA", row["error"])

    def test_request_rules(self):
        with self.assertRaises(ValueError):
            RunHkRequest.model_validate(mock_body(dry_run=False))           # real run without session
        with self.assertRaises(ValueError):
            RunHkRequest.model_validate(mock_body(r2_folder="x"))           # two sources


class SavedImmdFake(ImmdFake):
    """ImmdFake that also holds one saved application (ref_no 100000001, DOB of the mock case)."""

    SAVED_TRN, SAVED_ALT = "8380000000000009", "8380000000000010"

    def __init__(self, saved_files=None, **kw):
        super().__init__(**kw)
        self.deleted, self.searched = [], []
        names = saved_files or [("TRAVEL_DOC", "passport.jpg"), ("TRANSPORT_ARRANGE", "ve.pdf"),
                                ("OTHER", "cu_bo_di.jpg"), ("PHOTO", "anh_the.jpg")]
        self.saved_docs = [{"docType": t, "appNo": "APP", "fullFilename": f"{t}#APP#{n}", "filename": n,
                            "thumb": "T", "filesize": 1} for t, n in names]

    def search_saved_app(self, ref_no, dob):
        self.searched.append((ref_no, dob))
        if ref_no != "100000001" or dob != "01/02/1990":
            raise run.ImmdError("searchSavedAppInfo", "không tìm thấy", 400)
        return self.SAVED_TRN

    def retrieve_app(self, trn, dob):
        assert (trn, dob) == (self.SAVED_TRN, "19900201")
        form = form_builder.build_draw_body(HkCase.model_validate(mock_body()["case"]), trn, self.SAVED_ALT, [])["form1003A"]
        form.update({"ern": "OLD-ERN", "occupation": "OLD JOB", "selectedvalueCompansion": -1,
                     "suppDocList": copy.deepcopy(self.saved_docs)})
        form.pop("signature", None)
        return {"trn": trn, "partyRole": "10", "appType": "2VT4", "appVer": "2511", "saveExpiredOn": "20270110",
                "form1003A": form,
                "applicationInfo": {"trn": trn, "altTrn": self.SAVED_ALT, "refNo": "100000001", "saveCnt": 1, "seq": 1}}

    def delete_file(self, trn, alt_trn, full_filename):
        self.deleted.append((trn, full_filename))

    def save_case(self, body):
        self.saved = body
        return {**body, "refNo": body["applicationInfo"].get("refNo") or "100000002", "saveExpiredOn": "20270120",
                "applicationInfo": {**body["applicationInfo"], "saveCnt": 2}}


class EditTest(unittest.TestCase):
    def setUp(self):
        self.fake = SavedImmdFake()
        self.store = hs.HkSessionStore(client_factory=lambda: self.fake, clock=Clock())
        for x in (mock.patch.object(hs, "log_event"), mock.patch.object(run, "log_event"),
                  mock.patch.object(self.store, "_ensure_keeper")):
            x.start()
            self.addCleanup(x.stop)
        patch_side_effects(self)
        self.edit_db = mock.patch.object(run.hk_application, "finish_edit", return_value=5).start()
        self.addCleanup(mock.patch.stopall)

    def ready_session(self):
        sid = self.store.start("bao")["session_id"]
        self.store.submit_captcha(sid, "bao", "AB12")
        return sid

    def body(self, **over):
        return mock_body(edit={"ref_no": "100000001"}, **over)

    def test_plan_keeps_same_slot_and_name(self):
        U = run.Upload
        uploads = [U("passport.jpg", "passport", "TRAVEL_DOC", b"x"), U("ve.pdf", "ve", "TRANSPORT_ARRANGE", b"x"),
                   U("moi.pdf", "khac", "OTHER", b"x")]
        plan, dropped = run.plan_edit_files(self.fake.saved_docs, uploads, ["VE.pdf"])
        self.assertEqual([k for k, _ in plan], ["keep", "upload", "upload"])
        self.assertEqual(sorted(d["filename"] for d in dropped), ["anh_the.jpg", "cu_bo_di.jpg", "ve.pdf"])

    def test_dry_run_without_session_does_not_touch_immd(self):
        r = run.run(RunHkRequest.model_validate(self.body()), self.store)
        self.assertFalse(r["edit"]["checked"])
        self.assertEqual(self.fake.searched, [])
        self.assertTrue(any("session_id" in w for w in r["warnings"]))

    def test_dry_run_with_session_lists_changes_and_keeps_session(self):
        sid = self.ready_session()
        r = run.run(RunHkRequest.model_validate(self.body(session_id=sid)), self.store)
        e = r["edit"]
        self.assertTrue(e["checked"])
        changed = {c["key"]: (c["before"], c["after"]) for c in e["changes"]}
        self.assertEqual(changed.get("occupation"), ("OLD JOB", "COMPANY EMPLOYEE"))
        self.assertIn("selectedvalueCompansion", changed)            # -1 on ImmD (E-2930) -> 0
        self.assertEqual(e["files"]["keep"], ["passport.jpg", "anh_the.jpg"])
        self.assertIn("cu_bo_di.jpg", e["files"]["delete"])
        self.assertEqual(r["body"]["trn"], SavedImmdFake.SAVED_TRN)
        self.assertEqual(self.fake.uploads, [])
        self.assertIsNone(self.fake.saved)
        self.assertEqual(self.store.peek(sid).state, hs.STATE_READY)   # read only: the session can still run

    def test_real_run_saves_over_the_same_application(self):
        sid = self.ready_session()
        r = run.run(RunHkRequest.model_validate(self.body(session_id=sid, dry_run=False)), self.store)
        self.assertTrue(r["edited"])
        self.assertEqual((r["ref_no"], r["ref_no_before"], r["trn"]), ("100000001", "100000001", SavedImmdFake.SAVED_TRN))
        uploaded = [name for _, name, _, _ in self.fake.uploads]
        self.assertNotIn("passport.jpg", uploaded)                     # kept, not uploaded again
        self.assertNotIn("anh_the.jpg", uploaded)
        self.assertIn("xn_cong_viec.pdf", uploaded)
        f = self.fake.drawn["form1003A"]
        self.assertEqual((f["ern"], f["selectedvalueCompansion"], f["occupation"]), ("OLD-ERN", "0", "COMPANY EMPLOYEE"))
        self.assertEqual(self.fake.drawn["trn"], SavedImmdFake.SAVED_TRN)
        info = self.fake.saved["applicationInfo"]
        self.assertEqual((info["refNo"], info["newReference"], info["readyToSave"], info["altTrn"]),
                         ("100000001", False, True, SavedImmdFake.SAVED_ALT))
        self.assertIn(("8380000000000009", "OTHER#APP#cu_bo_di.jpg"), self.fake.deleted)
        self.assertEqual(self.edit_db.call_args.args[0], "100000001")
        self.assertEqual(self.edit_db.call_args.args[1]["ref_no"], "100000001")
        self.assertIsNone(self.store.peek(sid))

    def test_wrong_dob_is_400_and_session_stays(self):
        sid = self.ready_session()
        body = self.body(session_id=sid, dry_run=False)
        body["edit"]["ref_no"] = "999999999"
        with self.assertRaises(run.RunHkError) as cm:
            run.run(RunHkRequest.model_validate(body), self.store)
        self.assertEqual((cm.exception.status, cm.exception.step), (400, "searchSavedAppInfo"))
        self.assertEqual(self.store.peek(sid).state, hs.STATE_READY)
        self.assertIsNone(self.fake.saved)
        self.assertEqual(self.fake.deleted, [])

    def test_bad_ref_no_rejected_by_model(self):
        with self.assertRaises(ValueError):
            RunHkRequest.model_validate(mock_body(edit={"ref_no": "abc"}))


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.store = hs.HkSessionStore(client_factory=ImmdFake, clock=Clock())
        for x in (mock.patch.object(hs, "log_event"), mock.patch.object(self.store, "_ensure_keeper")):
            x.start()
            self.addCleanup(x.stop)
        patch_side_effects(self)

    def rows(self, r):
        return {row["key"]: row for s in r["preview"] for row in s["rows"]}

    def test_codes_become_words(self):
        r = run.run(RunHkRequest.model_validate(mock_body()), self.store)
        self.assertEqual([s["title"][:2] for s in r["preview"]], ["1.", "2.", "3.", "4.", "5.", "6."])
        rows = self.rows(r)
        self.assertEqual(rows["engGivenName"]["value"], "NGUYEN, VAN A")
        self.assertEqual(rows["nationality"]["value"], "VIETNAM (VNM)")
        self.assertEqual(rows["proposedNoVisit"]["value"], "Single (S)")
        self.assertEqual(rows["dobDay/Month/Year"]["value"], "01/02/1990")
        self.assertEqual(rows["contactNo"]["value"], "+84 912345678")
        self.assertIn("JAPAN", rows["visit*1"]["value"])
        self.assertEqual(rows["leisureItineraryInfo"]["value"], r["itinerary"]["summary"])
        self.assertEqual(rows["trn"]["value"], "(dry run, chưa có phiên)")
        self.assertFalse([k for k, row in rows.items() if row["warn"]])

    def test_empty_required_value_is_flagged(self):
        from hk import preview
        body = {"form1003A": {"engGivenName": ""}, "applicationInfo": {}}
        rows = {row["key"]: row for s in preview.build(body) for row in s["rows"]}
        self.assertTrue(rows["engGivenName"]["warn"])
        self.assertFalse(rows["employerName"]["warn"])


class RunHkEndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object))
        from fastapi.testclient import TestClient
        import server
        cls.client = TestClient(server.app)

    def setUp(self):
        p = mock.patch.dict(os.environ, {"ACCESS_GUARD": "enforce", "VISA_API_KEY": "shared"})
        p.start()
        self.addCleanup(p.stop)
        patch_side_effects(self)

    def test_needs_shared_key_and_dry_runs(self):
        body = mock_body()
        self.assertNotEqual(self.client.post("/run-hk", json=body).status_code, 200)
        self.assertNotEqual(self.client.post("/run-hk", json=body, headers={"X-Api-Key": "user-key"}).status_code, 200)
        r = self.client.post("/run-hk", json=body, headers={"X-Api-Key": "shared"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["dry_run"])
        bad = self.client.post("/run-hk", json={"dry_run": True}, headers={"X-Api-Key": "shared"})
        self.assertEqual(bad.status_code, 400)
        self.assertIn("errors", bad.json()["detail"])


if __name__ == "__main__":
    unittest.main()
