"""Make a fake Hong Kong case folder, as if n8n had read it and put it on R2, plus the /run-hk bodies and curl.

    python scripts/hk_make_mock_case.py                      # writes resources/hongkong/mock_case/
    python scripts/hk_make_mock_case.py --upload-r2 hk_mock/NGUYEN_VAN_A   # also puts the files on R2

Every file says SAMPLE and every value is made up. Use it with dry_run only: a real run would
create a fake application on the ImmD system.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "resources" / "hongkong" / "mock_case"
DEFAULT_R2_FOLDER = "hk_mock/NGUYEN_VAN_A"

CASE = {
    "job_id": "job-hk-mock",
    "house": "HAI",
    "applicant": {
        "surname": "NGUYEN", "given_names": "VAN A", "sex": "M", "dob": "01/02/1990",
        "place_of_birth": "HA NOI", "nationality": "VNM", "passport_no": "C0000000",
        "passport_issue": "01/01/2024", "passport_expiry": "01/01/2034", "passport_place": "HA NOI",
        "email": "khach.mau@example.com", "phone": "0912345678", "marital": "B",
        "address_lines": ["SO 1 PHO MAU", "PHUONG MAU", "HA NOI"],
    },
    "job": {
        "customer_group": "employee", "occupation": "COMPANY EMPLOYEE",
        "employer_name": "SAMPLE COMPANY LIMITED", "employer_address_lines": ["SO 2 DUONG MAU", "QUAN MAU", "HA NOI"],
        "salary_vnd_avg": 25000000, "deposit_vnd": 200000000,
    },
    "trip": {
        "entry_date": "01/03/2027", "days": 5, "journeys": "S", "tour": False,
        "accommodation": "SAMPLE HOTEL", "accommodation_address": "1 SAMPLE ROAD, TSIM SHA TSUI, KOWLOON",
        "flight_arr": "XX101 01/03/2027 10:25 HAN-HKG 13:30", "flight_dep": "XX102 05/03/2027 14:30 HKG-HAN 15:35", "itinerary": "",
        "previous_hk": [],
        "previous_visits": [{"date": "10/01/2024", "country": "JAPAN"}],
        "companions": [],
    },
    "files": [
        {"name": "passport.jpg", "kind": "passport"},
        {"name": "anh_the.png", "kind": "photo"},
        {"name": "cccd_truoc.jpg", "kind": "cccd_truoc"},
        {"name": "cccd_sau.jpg", "kind": "cccd_sau"},
        {"name": "xn_cong_viec.pdf", "kind": "xn_cong_viec"},
        {"name": "xn_so_du.pdf", "kind": "xn_so_du"},
        {"name": "visa_nhat.jpg", "kind": "visa_cu", "visit_index": 1},
        {"name": "ve.pdf", "kind": "ve"},
        {"name": "dat_phong.pdf", "kind": "dat_phong"},
    ],
    "signature": {"name": "chu_ky.png"},
}


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # Pillow < 10.1
        return ImageFont.load_default()


def page(title: str, lines: list[str], size=(827, 1169)) -> Image.Image:
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, size[0] - 20, size[1] - 20], outline=(180, 0, 0), width=4)
    d.text((50, 50), "SAMPLE - MAU THU - KHONG PHAI GIAY TO THAT", fill=(180, 0, 0), font=_font(26))
    d.text((50, 110), title, fill="black", font=_font(34))
    for i, line in enumerate(lines):
        d.text((50, 180 + i * 40), line, fill="black", font=_font(22))
    return img


def jpg(img: Image.Image) -> bytes:
    b = io.BytesIO(); img.save(b, "JPEG", quality=80); return b.getvalue()


def png(img: Image.Image) -> bytes:
    b = io.BytesIO(); img.save(b, "PNG"); return b.getvalue()


def pdf(img: Image.Image) -> bytes:
    b = io.BytesIO(); img.save(b, "PDF", resolution=100); return b.getvalue()


def make_files() -> dict[str, bytes]:
    a, j, t = CASE["applicant"], CASE["job"], CASE["trip"]
    card = (856, 540)
    photo = Image.new("RGB", (600, 800), (235, 235, 235))
    pd = ImageDraw.Draw(photo)
    pd.ellipse([200, 140, 400, 380], fill=(150, 150, 150))
    pd.rectangle([140, 400, 460, 800], fill=(150, 150, 150))
    pd.text((60, 30), "SAMPLE PHOTO", fill=(180, 0, 0), font=_font(40))
    sig = Image.new("RGBA", (900, 400), (255, 255, 255, 0))
    sd = ImageDraw.Draw(sig)
    sd.line([(120, 260), (220, 120), (300, 280), (380, 140), (470, 270), (560, 160), (700, 230)], fill="black", width=9)
    return {
        "passport.jpg": jpg(page("PASSPORT (SAMPLE)", [f"Surname: {a['surname']}", f"Given names: {a['given_names']}",
                                                       f"Date of birth: {a['dob']}", f"Passport no: {a['passport_no']}",
                                                       f"Expiry: {a['passport_expiry']}"], card)),
        "anh_the.png": png(photo),
        "cccd_truoc.jpg": jpg(page("CCCD MAT TRUOC (SAMPLE)", ["So: 001090000000", "NGUYEN VAN A"], card)),
        "cccd_sau.jpg": jpg(page("CCCD MAT SAU (SAMPLE)", ["Noi cu tru: " + ", ".join(a["address_lines"])], card)),
        "xn_cong_viec.pdf": pdf(page("XAC NHAN CONG VIEC (SAMPLE)", [j["employer_name"], j["occupation"],
                                                                      f"Luong: {j['salary_vnd_avg']:,} VND/thang"])),
        "xn_so_du.pdf": pdf(page("XAC NHAN SO DU (SAMPLE)", ["SAMPLE BANK", f"So du: {j['deposit_vnd']:,} VND"])),
        "visa_nhat.jpg": jpg(page("VISA CU (SAMPLE)", ["JAPAN", "Entry: 10/01/2024"], card)),
        "ve.pdf": pdf(page("VE MAY BAY (SAMPLE, KHONG CO GIA TRI)", [t["flight_arr"] + "  HAN-HKG",
                                                                      t["flight_dep"] + "  HKG-HAN"])),
        "dat_phong.pdf": pdf(page("DAT PHONG (SAMPLE, KHONG CO GIA TRI)", [t["accommodation"], t["accommodation_address"],
                                                                            "01/03/2027 - 05/03/2027"])),
        "chu_ky.png": png(sig),
    }


def bodies(r2_folder: str) -> dict:
    return {
        "run_hk_local_dry.json": {"dry_run": True, "local_folder": "resources/hongkong/mock_case", "case": CASE},
        "run_hk_r2_dry.json": {"dry_run": True, "r2_folder": r2_folder, "case": CASE},
        "case.json": CASE,
    }


CURL = """# /run-hk with the sample case (dry run: checks + builds the form, sends nothing to ImmD)
# HOST: http://127.0.0.1:10000 on the VPS (or the instance of the house); KEY: VISA_API_KEY of .env

# 1) files from this repo folder
curl -sS -X POST "$HOST/run-hk" -H "X-Api-Key: $KEY" -H "Content-Type: application/json" \\
     --data @resources/hongkong/mock_case/run_hk_local_dry.json

# 2) files from R2 (after: python scripts/hk_make_mock_case.py --upload-r2 {r2})
curl -sS -X POST "$HOST/run-hk" -H "X-Api-Key: $KEY" -H "Content-Type: application/json" \\
     --data @resources/hongkong/mock_case/run_hk_r2_dry.json

# Real run (ONLY with a real customer case): open a session on /web/hk, type the captcha, then add
#   "session_id": "<session_id shown on /web/hk>", "dry_run": false
# to the body. Answer: ref_no (ImmD reference), save_expired_on, trn, ern.
"""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upload-r2", metavar="FOLDER", nargs="?", const=DEFAULT_R2_FOLDER, default="")
    args = parser.parse_args(argv)
    r2_folder = args.upload_r2 or DEFAULT_R2_FOLDER

    OUT.mkdir(parents=True, exist_ok=True)
    files = make_files()
    for name, data in files.items():
        (OUT / name).write_bytes(data)
    for name, body in bodies(r2_folder).items():
        (OUT / name).write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "curl.txt").write_text(CURL.format(r2=r2_folder), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(files)} files + case.json, run_hk_*.json, curl.txt")

    if args.upload_r2:
        from utils.r2_env import build_r2_client
        s3, config = build_r2_client(log=False)
        for name, data in files.items():
            s3.put_object(Bucket=config.bucket_name, Key=f"{r2_folder}/{name}", Body=data)
        print(f"uploaded {len(files)} files to r2://{config.bucket_name}/{r2_folder}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
