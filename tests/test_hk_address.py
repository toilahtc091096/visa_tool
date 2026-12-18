import copy
import json
import unittest
from pathlib import Path
from unittest import mock

import requests

from hk import address, form_builder, preview, run
from hk.models import HkCase
from tests.test_hk_run import mock_body

FIXTURE = Path(__file__).parent / "fixtures" / "hk_addresslookup_tak_fung.json"
RESULTS = json.loads(FIXTURE.read_text(encoding="utf-8"))["structuredAddressDetails"]
HOTEL, HOTEL_ADDR = "HARBOUR GRAND KOWLOON", "20 TAK FUNG STREET, WHAMPOA GARDEN, HUNG HOM, KOWLOON"
FULL = "HARBOUR GRAND KOWLOON, 20 TAK FUNG STREET, KOWLOON CITY DISTRICT, KOWLOON"


def hotel_case(adi=None) -> HkCase:
    data = mock_body()["case"]
    data["trip"].update(accommodation=HOTEL, accommodation_address=HOTEL_ADDR, accommodation_adi=adi)
    return HkCase.model_validate(data)


class PickTest(unittest.TestCase):
    def test_hotel_found_among_other_buildings(self):
        r = address.pick(RESULTS, HOTEL, HOTEL_ADDR)
        self.assertEqual(r["refCSUid"], "3786518209T20050430")

    def test_same_name_other_street_refused(self):
        self.assertIsNone(address.pick(RESULTS, HOTEL, "88 SOME OTHER ROAD, KOWLOON"))
        self.assertIsNone(address.pick(RESULTS, HOTEL, "22 TAK FUNG STREET, HUNG HOM"))

    def test_other_building_same_address_refused(self):
        # a serviced apartment at the same street number is not the hotel
        self.assertIsNone(address.pick(RESULTS, "HARBOUR GRAND SERVICED SUITES", HOTEL_ADDR))

    def test_case_and_punctuation_ignored(self):
        self.assertIsNotNone(address.pick(RESULTS, "Harbour Grand Kowloon", "20, tak fung street, Hung Hom"))

    def test_find_hotel_tries_name_when_address_gives_nothing(self):
        calls = []

        def fake(q):
            calls.append(q)
            return [] if q == HOTEL_ADDR else RESULTS
        with mock.patch.object(address, "lookup", side_effect=fake):
            self.assertEqual(address.find_hotel(HOTEL, HOTEL_ADDR)["refCSUid"], "3786518209T20050430")
        self.assertEqual(calls, [HOTEL_ADDR, HOTEL])


class LookupTest(unittest.TestCase):
    def setUp(self):
        address._lookup_cached.cache_clear()
        self.addCleanup(address._lookup_cached.cache_clear)

    def test_url_and_parse(self):
        res = mock.Mock(status_code=200)
        res.json.return_value = {"structuredAddressDetails": RESULTS}
        with mock.patch.object(address.requests, "get", return_value=res) as get:
            out = address.lookup("  20 TAK FUNG  STREET ")
            address.lookup("20 TAK FUNG STREET")            # cached
        self.assertEqual(len(out), 4)
        get.assert_called_once()
        self.assertTrue(get.call_args.args[0].endswith("/addresslookup/20%20TAK%20FUNG%20STREET"))

    def test_errors(self):
        with mock.patch.object(address.requests, "get", side_effect=requests.Timeout()):
            with self.assertRaises(address.AddressLookupError):
                address.lookup("X")
        with mock.patch.object(address.requests, "get", return_value=mock.Mock(status_code=503)):
            with self.assertRaises(address.AddressLookupError):
                address.lookup("Y")


class FormTest(unittest.TestCase):
    def test_within_hong_kong_like_the_page(self):
        body = form_builder.build_draw_body(hotel_case(copy.deepcopy(RESULTS[0])), "1" * 16, "2" * 16, [])
        a = body["form1003A"]["accommodationAddress"]
        self.assertEqual((a["addrFmt"], a["langInd"], a["unitDescptr"], a["floorDescn"], a["unit"]), ("S", "E", "", None, None))
        self.assertEqual((a["addrLine1"], a["addrLine2"], a["addrLine3"]), (None, None, None))
        self.assertEqual((a["fullAddress"], a["addrDisplay"]), (FULL, FULL))
        self.assertEqual(a["adiAddress"], RESULTS[0])
        self.assertEqual(body["form1003A"]["accommodation"], HOTEL)
        row = next(r for s in preview.build(body) for r in s["rows"] if r["key"] == "accommodationAddress")
        self.assertEqual(row["value"], FULL + " (Within Hong Kong)")

    def test_other_address_without_lookup(self):
        a = form_builder.build_draw_body(hotel_case(), "1" * 16, "2" * 16, [])["form1003A"]["accommodationAddress"]
        self.assertEqual((a["addrFmt"], a["addrLine1"], a["addrDisplay"]), ("O", HOTEL_ADDR, HOTEL_ADDR))


class RunStepTest(unittest.TestCase):
    def test_found(self):
        with mock.patch.object(address, "find_hotel", return_value=RESULTS[0]):
            case, warn = run.add_hotel_address(hotel_case())
        self.assertIsNone(warn)
        self.assertEqual(case.trip.accommodation_adi["refCSUid"], "3786518209T20050430")

    def test_not_found_or_down_falls_back(self):
        with mock.patch.object(address, "find_hotel", return_value=None):
            case, warn = run.add_hotel_address(hotel_case())
        self.assertIsNone(case.trip.accommodation_adi)
        self.assertIn("Other Address", warn)
        with mock.patch.object(address, "find_hotel", side_effect=address.AddressLookupError("HTTP 503")):
            case, warn = run.add_hotel_address(hotel_case())
        self.assertIn("HTTP 503", warn)


if __name__ == "__main__":
    unittest.main()
