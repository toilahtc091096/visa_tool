import json
import unittest

from hk import immd_codes
from scripts import hk_extract_codes as extract


class CodeTablesTest(unittest.TestCase):
    def test_country_lists(self):
        names = {i["code"]: i["name"] for i in immd_codes.codes()["visit_countries"]}
        self.assertEqual(names["VNM"], "VIETNAM")
        self.assertEqual(names["JPN"], "JAPAN")
        self.assertEqual(names["TWP"], "- Mainland")     # TWP is Mainland China, not Taiwan
        self.assertEqual(names["TWN"], "- Taiwan")

    def test_lookup_by_name(self):
        self.assertEqual(immd_codes.visit_country_code("JAPAN"), "JPN")
        self.assertEqual(immd_codes.visit_country_code("China"), "TWP")
        self.assertEqual(immd_codes.visit_country_code("Trung Quốc"), "TWP")
        self.assertEqual(immd_codes.visit_country_code("Taiwan"), "TWN")
        self.assertEqual(immd_codes.visit_country_code("Hàn Quốc"), "KOR")
        self.assertEqual(immd_codes.visit_country_code("TWP"), "TWP")
        self.assertEqual(immd_codes.visit_country_code("Atlantis"), "")
        self.assertEqual(immd_codes.nationality_code("Viet Nam"), "VNM")
        self.assertEqual(immd_codes.companion_country_code("VIETNAM"), "VNM")

    def test_every_alias_exists_in_visit_list(self):
        visit = {i["code"] for i in immd_codes.codes()["visit_countries"]}
        for alias, code in immd_codes.COUNTRY_ALIASES.items():
            self.assertIn(code, visit, alias)

    def test_radios_and_types(self):
        self.assertEqual(immd_codes.radio_values("maritalStatus"), ["B", "M", "S", "D", "W", "O"])
        self.assertEqual(immd_codes.radio_values("proposedNoVisit"), ["S", "D", "T", "M"])
        types = {i["code"]: i["name"] for i in immd_codes.codes()["travel_doc_types"]}
        self.assertEqual(types["P"], "Passport")
        self.assertEqual(immd_codes.max_length("leisureItineraryInfo"), 300)
        self.assertEqual(immd_codes.max_length("engGivenName"), 40)


class BlankFormTest(unittest.TestCase):
    def test_no_applicant_data_left(self):
        form = immd_codes.blank_form()
        self.assertEqual(extract.leftover_values(form), [])
        self.assertEqual(form["appType"], "2VT4")
        self.assertEqual(form["form1003A"]["suppDocList"], [])
        self.assertEqual(form["form1003A"]["engGivenName"], "")
        self.assertIn("visitCountries3", form["form1003A"])
        self.assertIn("compansionRelation8", form["form1003A"])

    def test_blank_value_rules(self):
        sample = {"appVer": "2511", "x": "NAME", "n": 5, "b": True, "l": [1], "z": None,
                  "addr": {"addrFmt": "O", "addrLine1": "STREET"}}
        self.assertEqual(extract.blank_value("", sample),
                         {"appVer": "2511", "x": "", "n": 0, "b": False, "l": [], "z": None,
                          "addr": {"addrFmt": "O", "addrLine1": ""}})


class JsParsingTest(unittest.TestCase):
    def test_js_string_escapes(self):
        self.assertEqual(extract.js_string('"\\u65e5\\u672c"'), "日本")
        self.assertEqual(extract.js_string("'\"OTHERS\" '"), '"OTHERS" ')
        self.assertEqual(extract.js_string('"a\\x41b"'), "aAb")

    def test_parse_en_list_with_extra_fields(self):
        js = '[{twpGp:"Y",tdType:"P",tdTypeDesc:"Passport",show:!0},{natCd:"JPN",natDesc:"JAPAN"}]'
        self.assertEqual(extract.parse_en_list(js, 0), [("P", "Passport"), ("JPN", "JAPAN")])


if __name__ == "__main__":
    unittest.main()
