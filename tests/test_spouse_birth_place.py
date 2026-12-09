"""Chinese spouse: birthCity / birthCounty are COVA codes from china_locations.json,
taken from n8n's codes, else the spouse's address, else the inviter's place."""

import sys
import types
import unittest
from types import SimpleNamespace

sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object))

import constants  # noqa: E402,F401  (import order: avoids a circular import)
from flows.flow_step.step_05_save_family_work_education import _fill_spouse_birth_place_in_china  # noqa: E402
from utils.china_location import place_from_codes  # noqa: E402


def ctx(**kw):
    base = dict(
        spouseBirthCountry="CHN", spouseBirthCity="", spouseBirthCounty="", spouseAddress="",
        visa_type="Q1", inviterProvincePinyin="GuangDong", inviterCityPinyin="Shenzhen",
        inviterDistrictPinyin="Bao'an Qu", inviterIdCard="", inviterAddress="",
    )
    return SimpleNamespace(**{**base, **kw})


class PlaceFromCodesTest(unittest.TestCase):
    def test_valid_city_and_county(self):
        self.assertEqual(place_from_codes("hgh", "330111")["county_code"], "330111")
        self.assertEqual(place_from_codes("HGH", "330111")["city_code"], "HGH")

    def test_county_of_another_city_dropped(self):
        found = place_from_codes("HGH", "440306")
        self.assertEqual(found["city_code"], "HGH")
        self.assertNotIn("county_code", found)

    def test_outside_code_refused(self):
        self.assertEqual(place_from_codes("XYZ", "330111"), {})
        self.assertEqual(place_from_codes("", ""), {})


class FillSpouseBirthPlaceTest(unittest.TestCase):
    def test_codes_from_n8n_used(self):
        c = ctx(spouseBirthCity="HGH", spouseBirthCounty="330111")
        _fill_spouse_birth_place_in_china(c)
        self.assertEqual((c.spouseBirthCity, c.spouseBirthCounty), ("HGH", "330111"))

    def test_spouse_address_when_no_codes(self):
        c = ctx(spouseAddress="浙江省杭州市富阳区常安镇东村坞村59号")
        _fill_spouse_birth_place_in_china(c)
        self.assertEqual((c.spouseBirthCity, c.spouseBirthCounty), ("HGH", "330111"))

    def test_inviter_place_as_last_resort(self):
        c = ctx(spouseBirthCity="XYZ")
        _fill_spouse_birth_place_in_china(c)
        self.assertEqual((c.spouseBirthCity, c.spouseBirthCounty), ("SZX", "440306"))

    def test_m_keeps_sent_when_nothing_resolves(self):
        c = ctx(visa_type="M", spouseBirthCity="XYZ", spouseBirthCounty="1")
        _fill_spouse_birth_place_in_china(c)
        self.assertEqual((c.spouseBirthCity, c.spouseBirthCounty), ("XYZ", "1"))

    def test_m_uses_valid_codes(self):
        c = ctx(visa_type="M", spouseBirthCity="HGH", spouseBirthCounty="330111")
        _fill_spouse_birth_place_in_china(c)
        self.assertEqual((c.spouseBirthCity, c.spouseBirthCounty), ("HGH", "330111"))

    def test_vietnamese_spouse_untouched(self):
        c = ctx(spouseBirthCountry="VNM", spouseBirthCity="DA NANG")
        _fill_spouse_birth_place_in_china(c)
        self.assertEqual(c.spouseBirthCity, "DA NANG")


if __name__ == "__main__":
    unittest.main()
