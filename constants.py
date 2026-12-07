import env_loader  # noqa: F401
import os
from dataclasses import dataclass
import random

"""Shared constants for API headers and site defaults."""

BASE_URL = "https://consular.mfa.gov.cn/VISA/api/cova-service/Visa/Apply/V1"
BASE_STATE_URL = "https://consular.mfa.gov.cn/VISA/api/cova-service/Visa/State/V1"
CHECK_OLD_LIST_BASE_URL = "https://bio.visaforchina.cn/staging-api"
R2_ENDPOINT_URL = os.getenv(
    "R2_ENDPOINT_URL",
    "https://522ae3a4b22b1889539177ef851c51ba.r2.cloudflarestorage.com",
)
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID", "")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY", "")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME", "visa-data")
BASE_FILE_UPLOAD_URL = (
    "https://consular.mfa.gov.cn/VISA/api/cova-service/VaApMaterial/V1"
)
PASSPORT_FILE_FOLDER = "resrouces/data"
# Region served by this server (set REGION in its .env): "north" = Hanoi
# embassy, "south" = Ho Chi Minh City consulate. The region picks the embassy
# code and the COVA material codes (UPLOAD_FILE_CODE_BY_VISA_TYPE).
REGION_NORTH = "north"
REGION_SOUTH = "south"
REGION = os.getenv("REGION", REGION_NORTH).strip().lower() or REGION_NORTH
if REGION not in (REGION_NORTH, REGION_SOUTH):
    raise RuntimeError(f"REGION must be 'north' or 'south', got {REGION!r}")
EMBASSY_BY_REGION = {
    REGION_NORTH: "3001VNVNMA",
    REGION_SOUTH: "3001VNVNMB",
}
DEFAULT_EMBASSY = os.getenv("EMBASSY", "").strip() or EMBASSY_BY_REGION[REGION]
if not DEFAULT_EMBASSY:
    raise RuntimeError(f"No embassy code for REGION={REGION!r}; set EMBASSY in .env")
DEFAULT_LANG = "en_US"
cityzen_status = "702001"
OLD_APPLY_STATUS_APPROVED = "审核通过"
OLD_APPLY_ID_FOR_TEST_TOKEN = os.getenv(
    "OLD_APPLY_ID_FOR_TEST_TOKEN", "2026052752203677110"
).strip()
LOGIN_API_URL = "https://bio.visaforchina.cn/staging-api/application/online/login"
NORMAL_ACCEPT = "application/json, text/plain, */*"
DEFAULT_VI_LANGUAGE = "vi-VN"
LOGIN_DEFAULT_ORIGIN = "https://bio.visaforchina.cn"

DEFAULT_EMAIL = os.getenv("DEFAULT_EMAIL", "dulichgiangson03@gmail.com").strip()
DEFAULT_GUID = os.getenv("DEFAULT_GUID", "17097129405490").strip()
# Fixed emergency contact (both regions), used when the /run payload has none.
# Name "NGUYỄN THỊ YẾN LY" -> family "NGUYEN", given "THI YEN LY".
EMERGENCY_CONTACT_NAME = os.getenv("EMERGENCY_CONTACT_NAME", "").strip()
EMERGENCY_CONTACT_PHONE = os.getenv("EMERGENCY_CONTACT_PHONE", "").strip()
EMERGENCY_CONTACT_EMAIL = os.getenv("EMERGENCY_CONTACT_EMAIL", "").strip()
EMERGENCY_CONTACT_RELATION = os.getenv("EMERGENCY_CONTACT_RELATION", "BAN").strip()
DEFAULT_UID = os.getenv("DEFAULT_UID", "b1faa1d7dbe749acbf94c6818cdebcb7").strip()
ORIGIN = "https://consular.mfa.gov.cn"
REFERER = "https://consular.mfa.gov.cn/VISA/node"
PLT = "vcenter"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
)

SEC_CH_UA = '"Chromium";v="148", "Google Chrome";v="148", "Not/A)Brand";v="99"'

MY_VISA_TYPE = {"L15", "L30", "M", "Q", "F"}

HOTEL_DATA = {
    "UNDER_18": (
        {
            "hotel": [
                "Nanxing_hotel.docx",
            ]
        }
    ),
    "L15": (
        {
            "hotel": [
                # "Nanxing_hotel.docx",
                "L_Magic_Design_hotel.docx",
                "hantao_hotel.docx",
                "Pazhou_Exhibition_Huanzpu_GzuangChau.docx",
            ]
        }
    ),
    "L30": (
        {
            "hotel": [
                "GreenTree_Inn_Beejin.docx",
                "Holiday_Inn_Express_ShangHai.docx",
                "Lanvande_Hotel_GzuangChau.docx",
            ]
        }
    ),
}

CV_DATA = os.getenv("CV_DATA", "CV.docx").strip() or "CV.docx"

ENTRIES_TYPE = {"S": "703001", "D": "703002", "M": "703003"}
SERVICE_VISA_TYPE = {
    "L": ({"I", "G"}),
    "M": ({"MT", "MP", "MO"}),
    "Q1": ({"QCN", "QPR", "QFC"}),
    "Q2": ({"QCV", "QPV"}),
    "F": ({"AE", "CE", "RE", "NGO", "VOL", "FE", "GSM"}),
    "X1": ({"L"}),
    "X2": ({"S"}),
    # S2: SFM = family member visiting a foreigner in China (<= 180 days),
    #     SPM = other personal matters (litigation, inheritance, medical, property)
    "S2": ({"SFM", "SPM"}),
}
VISA_TYPE_VALUE = {
    "L": {
        "I": ({"visaPurpose": 709001, "visaType": 710001}),
        "G": ({"visaPurpose": 709001, "visaType": 710002}),
    },
    "M": {
        "T": ({"visaPurpose": 709002, "visaType": 710003}),
        "P": ({"visaPurpose": 709002, "visaType": 710004}),
        "O": ({"visaPurpose": 709002, "visaType": 710005}),
    },
    "Q1": {
        "QCN": {"visaPurpose": 709004, "visaType": 710013},
        "QPR": {"visaPurpose": 709004, "visaType": 710014},
        "QFC": {"visaPurpose": 709004, "visaType": 710015},
    },
    "Q2": {
        "QCV": {"visaPurpose": 709005, "visaType": 710016},
        "QPV": {"visaPurpose": 709005, "visaType": 710017},
    },
    "F": {
        "AE": {"visaPurpose": 709003, "visaType": 710006},
        "CE": {"visaPurpose": 709003, "visaType": 710007},
        "RE": {"visaPurpose": 709003, "visaType": 710008},
        "NGO": {"visaPurpose": 709003, "visaType": 710009},
        "VOL": {"visaPurpose": 709003, "visaType": 710010},
        "FE": {"visaPurpose": 709003, "visaType": 710011},
        "GSM": {"visaPurpose": 709003, "visaType": 710012},
    },
    "X1": {"L": {"visaPurpose": 709009, "visaType": 710023}},
    "X2": {"S": {"visaPurpose": 709010, "visaType": 710022}},
    "S2": {
        "SFM": {"visaPurpose": 709007, "visaType": 710020},
        "SPM": {"visaPurpose": 709007, "visaType": 710021},
    },
}
APPLY_VISA_VALIDITY = {
    "L": 3,
    "M": 3,
    "Q1": 6,
    "Q2": 6,
    "F": 3,
    "X1": 3,
    "X2": 3,
    "S2": 6,
}
VISA_TYPE_DAY_VALUE = {"L": ({"15", "30"}), "M": ({"MT", "MP", "MO", "30", "90"})}
SERVICE_TYPE_NORMAL_EXPRESS = {"N": "701001", "E": "701002"}

VIETNAMESE_NAMES = (
    "Nguyen Van An",
    "Tran Thi Binh",
    "Le Van Cuong",
    "Pham Thi Dung",
    "Hoang Van Em",
    "Vu Thi Phuong",
    "Dang Van Giang",
    "Bui Thi Hoa",
    "Do Van Hung",
    "Ngo Thi Lan",
    "Phan Van Minh",
    "Truong Thi Nga",
    "Ly Van Oanh",
    "Vo Thi Quynh",
    "Dinh Van Son",
    "Mai Thi Tam",
    "Cao Van Uyen",
    "Luu Thi Van",
    "Ta Van Xuan",
    "Chu Thi Yen",
    "Nguyen Thi Anh",
    "Tran Van Bach",
    "Le Thi Cam",
    "Pham Van Dat",
    "Hoang Thi Ha",
    "Vu Van Khoa",
    "Dang Thi Linh",
    "Bui Van Manh",
    "Do Thi Ngoc",
    "Ngo Van Phuc",
    "Phan Thi Quyen",
    "Truong Van Sang",
    "Ly Thi Thu",
    "Vo Van Tuan",
    "Dinh Thi Uyen",
    "Mai Van Vinh",
    "Cao Thi Xuan",
    "Luu Van Yen",
    "Ta Thi Bich",
    "Chu Van Chinh",
    "Nguyen Van Duc",
    "Tran Thi Giang",
    "Le Van Hieu",
    "Pham Thi Kim",
    "Hoang Van Long",
    "Vu Thi Mai",
    "Dang Van Nam",
    "Bui Thi Oanh",
    "Do Van Phu",
    "Ngo Thi Thao",
)

VIETNAMESE_COMPANY_NAMES = (
    "Masan Group",
    "Vinamilk",
    "Hoang Anh Gia Lai",
    "AIA Vietnam",
    "Prudential Vietnam",
    "Dien Quang",
    "REE Corporation",
    "KIDO Group",
    "Hoa Phat Group",
    "Dat Xanh Group",
    "Novaland",
    "Nam Long Group",
    "Becamex IDC",
    "Saigon Co.op",
    "Petrolimex",
    "PV Gas",
    "PV Oil",
    "PTSC",
    "Vingroup Retail",
    "Thaco Group",
    "Truong Hai Auto",
    "Gia Lai Electricity",
    "Coteccons",
    "Hoa Sen Group",
    "Duc Giang Chemicals",
    "Tien Phong Plastic",
    "Satra",
    "Lotte Mart Vietnam",
    "Central Retail Vietnam",
    "Masan Consumer",
    "VNG Corporation",
    "CMC Corporation",
    "Cong ty TNHH Thuong mai Dich vu An Phat",
    "Cong ty TNHH San xuat va Thuong mai Minh Long",
    "Cong ty TNHH Co khi Xay dung Tien Dat",
    "Cong ty TNHH MTV Phat Trien Dong A",
    "Cong ty TNHH MTV Dich vu Van tai Hoa Binh",
    "Cong ty Co phan Dau tu va Phat trien Viet Hung",
    "Cong ty Co phan Thuong mai va Dich vu Hoang Gia",
    "Cong ty Co phan Cong nghe So Dai Viet",
)
MALE_VIETNAMESE_NAMES = (
    "Nguyen Van An",
    "Le Van Cuong",
    "Hoang Van Em",
    "Dang Van Giang",
    "Do Van Hung",
    "Phan Van Minh",
    "Dinh Van Son",
    "Cao Van Uyen",
    "Ta Van Xuan",
    "Tran Van Bach",
    "Pham Van Dat",
    "Vu Van Khoa",
    "Bui Van Manh",
    "Ngo Van Phuc",
    "Truong Van Sang",
    "Vo Van Tuan",
    "Mai Van Vinh",
    "Chu Van Chinh",
    "Nguyen Van Duc",
    "Le Van Hieu",
    "Hoang Van Long",
    "Dang Van Nam",
    "Do Van Phu",
    "Tran Van Hai",
    "Pham Van Khanh",
    "Ngo Van Tai",
    "Bui Van Thanh",
    "Ly Van Trung",
    "Cao Van Bao",
    "Vu Van Tien",
)
FEMALE_VIETNAMESE_NAMES = (
    "Tran Thi Binh",
    "Pham Thi Dung",
    "Vu Thi Phuong",
    "Bui Thi Hoa",
    "Ngo Thi Lan",
    "Truong Thi Nga",
    "Ly Van Oanh",
    "Vo Thi Quynh",
    "Mai Thi Tam",
    "Luu Thi Van",
    "Chu Thi Yen",
    "Nguyen Thi Anh",
    "Le Thi Cam",
    "Hoang Thi Ha",
    "Dang Thi Linh",
    "Do Thi Ngoc",
    "Phan Thi Quyen",
    "Ly Thi Thu",
    "Dinh Thi Uyen",
    "Cao Thi Xuan",
    "Ta Thi Bich",
    "Tran Thi Giang",
    "Pham Thi Kim",
    "Vu Thi Mai",
    "Bui Thi Oanh",
    "Ngo Thi Thao",
    "Nguyen Thi Huong",
    "Le Thi My",
    "Hoang Thi Nhi",
    "Pham Thi Trang",
)

EDUCATION_DEGREE_TYPE = (("Junior_College", "714004", "DAI HOC"),)

EDUCATION_SCHOOL_NAMES = (
    "NGO QUYEN",
    "PHUNG HUNG",
    "TON THAT THUYET",
    "TRAN PHU",
    "LE QUY DON",
    "NGUYEN TRAI",
    "NGUYEN HUE",
    "CHU VAN AN",
    "TRAN HUNG DAO",
    "LE HONG PHONG",
    "PHAN CHAU TRINH",
    "NGUYEN DU",
    "PHAM VAN DONG",
    "VO THI SAU",
    "HA HUY TAP",
    "LUONG THE VINH",
    "TRAN DAI NGHIA",
    "LE LAI",
    "TRAN NHAN TONG",
    "LY THUONG KIET",
    "NGUYEN BINH KHIEM",
    "PHAN BOI CHAU",
    "HUYNH THUC KHANG",
    "NGUYEN TAT THANH",
    "DONG DA",
    "BA TRIEU",
    "QUANG TRUNG",
    "HUNG VUONG",
    "TRUONG CHINH",
    "TO HIEU",
    "PHAM NGU LAO",
    "NGO SI LIEN",
    "PHAN DINH PHUNG",
    "NGUYEN THAI HOC",
    "MAC DINH CHI",
    "LE NGOC HAN",
    "MAU THANH",
    "TAY SON",
    "AN DUONG VUONG",
    "DONG KHOI",
    "THANH CONG",
    "HOANG HOA THAM",
    "DINH TIEN HOANG",
    "LE DAI HANH",
    "TRUNG VUONG",
    "GIA LONG",
    "MINH MANG",
    "THIEU TRI",
    "TU DUC",
    "PHU DONG",
    "VAN LANG",
    "AU LAC",
)

EDUCATION_UNIVERSITY_SCHOOL_NAMES_HANOI = (
    "DAI HOC BAC KHOA HA NOI",
    "DAI HOC QUOC GIA HA NOI",
    "DAI HOC CONG NGHE - DAI HOC QUOC GIA HA NOI",
    "DAI HOC KINH TE QUOC DAN",
    "DAI HOC NGOAI THUONG",
    "DAI HOC KHOA HOC XA HOI VA NHAN VAN",
    "DAI HOC SU PHAM HA NOI",
    "DAI HOC Y HA NOI",
    "HOC VIEN NGAN HANG",
    "HOC VIEN CONG NGHE BUU CHINH VIEN THONG",
    "DAI HOC XAY DUNG HA NOI",
    "DAI HOC GIAO THONG VAN TAI",
    "DAI HOC MO HA NOI",
    "DAI HOC THUY LOI",
    "DAI HOC THANG LONG",
    "DAI HOC PHUONG DONG",
    "DAI HOC DIEN LUC",
    "DAI HOC LAO DONG - XA HOI",
    "DAI HOC HA NOI",
    "DAI HOC VAN HOA HA NOI",
    "DAI HOC MY THUAT CONG NGHIEP",
    "DAI HOC SAN KHAU DIEN ANH HA NOI",
    "DAI HOC KIEN TRUC HA NOI",
    "HOC VIEN NGOAI GIAO",
    "HOC VIEN TAI CHINH",
)

EDUCATION_UNIVERSITY_SCHOOL_NAMES_HCM = (
    "DAI HOC BACH KHOA - DAI HOC QUOC GIA TP HCM",
    "DAI HOC KHOA HOC TU NHIEN - DAI HOC QUOC GIA TP HCM",
    "DAI HOC KHOA HOC XA HOI VA NHAN VAN - DAI HOC QUOC GIA TP HCM",
    "DAI HOC CONG NGHE THONG TIN - DAI HOC QUOC GIA TP HCM",
    "DAI HOC QUOC TE - DAI HOC QUOC GIA TP HCM",
    "DAI HOC KINH TE TP HCM",
    "DAI HOC KINH TE - LUAT",
    "DAI HOC SU PHAM TP HCM",
    "DAI HOC SU PHAM KY THUAT TP HCM",
    "DAI HOC Y DUOC TP HCM",
    "DAI HOC NONG LAM TP HCM",
    "DAI HOC NGAN HANG TP HCM",
    "DAI HOC TON DUC THANG",
    "DAI HOC MO TP HCM",
    "DAI HOC CONG NGHIEP TP HCM",
    "DAI HOC VAN LANG",
    "DAI HOC HOA SEN",
    "DAI HOC KIEN TRUC TP HCM",
    "DAI HOC LUAT TP HCM",
    "DAI HOC SAI GON",
    "DAI HOC GIAO THONG VAN TAI TP HCM",
    "DAI HOC TAI CHINH - MARKETING",
    "DAI HOC VAN HIEN",
    "DAI HOC NGUYEN TAT THANH",
    "DAI HOC CONG NGHE TP HCM",
)

# High schools (THPT), used for older applicants (see EDUCATION_HIGH_SCHOOL_MIN_AGE).
EDUCATION_HIGH_SCHOOL_NAMES_HANOI = (
    "THPT CHU VAN AN",
    "THPT VIET DUC",
    "THPT TRAN PHU - HOAN KIEM",
    "THPT KIM LIEN",
    "THPT PHAN DINH PHUNG",
    "THPT YEN HOA",
    "THPT NGUYEN TRAI - BA DINH",
    "THPT THANG LONG",
    "THPT DOAN KET - HAI BA TRUNG",
    "THPT TRAN NHAN TONG",
    "THPT CAU GIAY",
    "THPT LE QUY DON - HA DONG",
    "THPT NGOC HOI",
    "THPT DONG DA",
    "THPT QUANG TRUNG - DONG DA",
    "THPT HOANG VAN THU",
    "THPT NGUYEN GIA THIEU",
    "THPT LY THUONG KIET",
    "THPT TAY HO",
    "THPT XUAN DINH",
)
EDUCATION_HIGH_SCHOOL_NAMES_HCM = (
    "THPT LE HONG PHONG",
    "THPT NGUYEN THI MINH KHAI",
    "THPT NGUYEN THUONG HIEN",
    "THPT BUI THI XUAN",
    "THPT TRAN DAI NGHIA",
    "THPT GIA DINH",
    "THPT MARIE CURIE",
    "THPT LE QUY DON - QUAN 3",
    "THPT NGUYEN HUU HUAN",
    "THPT VO TRUONG TOAN",
    "THPT NGUYEN DU - QUAN 10",
    "THPT TRUNG VUONG",
    "THPT PHU NHUAN",
    "THPT NGUYEN CONG TRU",
    "THPT TRAN PHU - TAN PHU",
    "THPT HUNG VUONG",
    "THPT THANH DA",
    "THPT NGUYEN TRAI - QUAN 4",
    "THPT LUONG THE VINH",
    "THPT TEN LO MAN",
)

# Default school lists per region (when /run gives none and no old application).
EDUCATION_UNIVERSITY_SCHOOL_NAMES_BY_REGION = {
    REGION_NORTH: EDUCATION_UNIVERSITY_SCHOOL_NAMES_HANOI,
    REGION_SOUTH: EDUCATION_UNIVERSITY_SCHOOL_NAMES_HCM,
}
EDUCATION_HIGH_SCHOOL_NAMES_BY_REGION = {
    REGION_NORTH: EDUCATION_HIGH_SCHOOL_NAMES_HANOI,
    REGION_SOUTH: EDUCATION_HIGH_SCHOOL_NAMES_HCM,
}
EDUCATION_UNIVERSITY_SCHOOL_NAMES = EDUCATION_UNIVERSITY_SCHOOL_NAMES_BY_REGION[REGION]
EDUCATION_HIGH_SCHOOL_NAMES = EDUCATION_HIGH_SCHOOL_NAMES_BY_REGION[REGION]

# Applicants this old or older get THPT instead of university in most cases.
EDUCATION_HIGH_SCHOOL_DEGREE = ("High_School", "714003", "THPT")
EDUCATION_HIGH_SCHOOL_MIN_AGE = 45
EDUCATION_HIGH_SCHOOL_RATIO = 0.8

FAMILY_PARENT_RELATION_MOTHER = "727003"
FAMILY_PARENT_RELATION_FATHER = "727002"
FAMILY_FATHER_NOT_APPLY_REMARK = "DA MAT"
FAMILY_DEFAULT_PHONE = "0931773485"
TRAVEL_PAY_FOR_SELF = "708001"
TRAVEL_PAY_FOR_OTHER = "708002"
TRAVEL_PAY_FOR_ORGANIZATION = "708003"
TRAVEL_EMERGENCY_RELATION = "NGUOI THAN"
TRAVEL_EMERGENCY_RELATION_MANAGER = "GIAM DOC"

JOB_TYPE = (
    ("Businessperson", "713003"),
    ("Company employee", "713004"),
    ("Entertainer", "713005"),
    ("Industrial/agricultural worker", "713006"),
    ("Student", "713007"),
    ("Member of parliament", "713011"),
    ("Government official", "713012"),
    ("Military personnel", "713013"),
    ("NGO staff", "713014"),
    ("Religious personnel", "713015"),
    ("Media representative", "713016"),
    ("Crew member", "713008"),
    ("Self-employed", "713009"),
    ("Unemployed", "713001"),
    ("Retired", "713010"),
    ("Academic", "713017"),
    ("Other", "713002"),
)

PREFER_JOB_TYPE = ("Self-employed",)  # Businessperson removed (both regions, 2026-11-27)
# Work info when neither the request nor an approved previous visa gives any:
# job type Self-employed, no work experience, with this remark.
SELF_EMPLOYED_NOT_APPLY_REMARK = "KINH DOANH TU DO"
# South: education info when neither the request nor an approved previous visa
# gives any: no education experience, with this remark.
EDUCATION_NOT_APPLY_REMARK = "DAI HOC"

JOB_TYPE_BY_LABEL = dict(JOB_TYPE)
# Family info, children[].profession (both regions): Student up to this age,
# then one of CHILD_WORKING_JOB_TYPES.
CHILD_STUDENT_MAX_AGE = 22
CHILD_WORKING_JOB_TYPES = ("Company employee",)  # Businessperson removed (both regions, 2026-11-27)
# Family info, spouses[].profession (both regions): one of these.
SPOUSE_JOB_TYPES = ("Company employee", "Self-employed")
SELF_EMPLOYED_JOB_DESCS = (
    "GIAM DOC",
    "PHO GIAM DOC",
    "TONG GIAM DOC",
    "PHO TONG GIAM DOC",
    "GIAM DOC DIEU HANH",
    "GIAM DOC KINH DOANH",
    "GIAM DOC TAI CHINH",
    "TRUONG PHONG",
    "PHO PHONG",
    "TRUONG BO PHAN",
    "PHO BO PHAN",
    "QUAN LY",
    "QUAN LY KINH DOANH",
    "QUAN LY DIEU HANH",
    "GIAM SAT",
)

VIETNAM_ADMIN = {
    "AN GIANG": [
        "LONG XUYEN",
        "CHAU DOC",
        "TAN CHAU",
        "AN PHU",
        "CHO MOI",
        "THOAI SON",
    ],
    "BAC NINH": ["BAC NINH", "TU SON", "YEN PHONG", "QUE VO", "THUAN THANH", "TIEN DU"],
    "CA MAU": ["CA MAU", "NAM CAN", "DAM DOI", "CAI NUOC", "TRAN VAN THOI", "U MINH"],
    "CAN THO": [
        "NINH KIEU",
        "BINH THUY",
        "CAI RANG",
        "O MON",
        "THOT NOT",
        "PHONG DIEN",
    ],
    "CAO BANG": [
        "CAO BANG",
        "BAO LAC",
        "BAO LAM",
        "HA QUANG",
        "TRUNG KHANH",
        "QUANG HOA",
    ],
    "DA NANG": [
        "HAI CHAU",
        "THANH KHE",
        "SON TRA",
        "NGU HANH SON",
        "LIEN CHIEU",
        "CAM LE",
    ],
    "DAK LAK": [
        "BUON MA THUOT",
        "EA KAR",
        "KRONG ANA",
        "KRONG PAK",
        "M'DRAK",
        "BUON DON",
    ],
    "DIEN BIEN": [
        "DIEN BIEN PHU",
        "MUONG NHE",
        "TUAN GIAO",
        "DIEN BIEN",
        "MUONG CHA",
        "NAM PO",
    ],
    "DONG NAI": [
        "BIEN HOA",
        "LONG KHANH",
        "TRANG BOM",
        "NHON TRACH",
        "VINH CUU",
        "LONG THANH",
    ],
    "DONG THAP": ["CAO LANH", "SA DEC", "HONG NGU", "LAP VO", "THANH BINH", "TAM NONG"],
    "GIA LAI": ["PLEIKU", "AN KHE", "AYUN PA", "CHU SE", "CHU PRONG", "DAK DOA"],
    "HA NOI": ["HOAN KIEM", "BA DINH", "DONG DA", "HA DONG", "CAU GIAY", "THANH TRI"],
    "HA TINH": ["HA TINH", "HONG LINH", "KY ANH", "NGHI XUAN", "CAN LOC", "HUONG SON"],
    "HAI PHONG": ["HONG BANG", "NGO QUYEN", "LE CHAN", "HAI AN", "KIEN AN", "DO SON"],
    "HUNG YEN": ["HUNG YEN", "MY HAO", "VAN LAM", "KHOAI CHAU", "YEN MY", "PHU CU"],
    "HUE": ["PHU XUAN", "THUAN HOA", "HUONG THUY", "HUONG TRA", "PHU VANG", "A LUOI"],
    "KHANH HOA": [
        "NHA TRANG",
        "CAM RANH",
        "NINH HOA",
        "VAN NINH",
        "DIEN KHANH",
        "CAM LAM",
    ],
    "LAI CHAU": [
        "LAI CHAU",
        "MUONG TE",
        "SIN HO",
        "PHONG THO",
        "TAN UYEN",
        "THAN UYEN",
    ],
    "LAM DONG": ["DA LAT", "BAO LOC", "DUC TRONG", "DI LINH", "LAM HA", "DON DUONG"],
    "LANG SON": ["LANG SON", "CAO LOC", "LOC BINH", "BAC SON", "CHI LANG", "HUU LUNG"],
    "LAO CAI": ["LAO CAI", "SA PA", "BAT XAT", "BAO THANG", "BAC HA", "MUONG KHUONG"],
    "NGHE AN": ["VINH", "CUA LO", "DIEN CHAU", "QUYNH LUU", "YEN THANH", "DO LUONG"],
    "NINH BINH": [
        "NINH BINH",
        "TAM DIEP",
        "GIA VIEN",
        "HOA LU",
        "YEN KHANH",
        "KIM SON",
    ],
    "PHU THO": ["VIET TRI", "PHU THO", "LAM THAO", "THANH SON", "DOAN HUNG", "TAN SON"],
    "QUANG NGAI": [
        "QUANG NGAI",
        "DUC PHO",
        "BINH SON",
        "SON TINH",
        "TU NGHIA",
        "LY SON",
    ],
    "QUANG NINH": ["HA LONG", "CAM PHA", "UONG BI", "MONG CAI", "DONG TRIEU", "CO TO"],
    "QUANG TRI": [
        "DONG HA",
        "QUANG TRI",
        "VINH LINH",
        "GIO LINH",
        "HUONG HOA",
        "HAI LANG",
    ],
    "SON LA": ["SON LA", "MOC CHAU", "MAI SON", "YEN CHAU", "BAC YEN", "PHU YEN"],
    "TAY NINH": [
        "TAY NINH",
        "HOA THANH",
        "TRANG BANG",
        "GO DAU",
        "BEN CAU",
        "DUONG MINH CHAU",
    ],
    "THAI NGUYEN": [
        "THAI NGUYEN",
        "SONG CONG",
        "PHO YEN",
        "DAI TU",
        "PHU BINH",
        "VO NHAI",
    ],
    "THANH HOA": [
        "THANH HOA",
        "SAM SON",
        "BIM SON",
        "NGHI SON",
        "HOANG HOA",
        "THO XUAN",
    ],
    "TP HO CHI MINH": [
        "SAI GON",
        "CHO LON",
        "GIA DINH",
        "THU DUC",
        "BINH THANH",
        "GO VAP",
    ],
    "TUYEN QUANG": [
        "TUYEN QUANG",
        "HA GIANG",
        "SON DUONG",
        "YEN SON",
        "BAC QUANG",
        "VI XUYEN",
    ],
    "VINH LONG": [
        "VINH LONG",
        "BINH MINH",
        "TAM BINH",
        "TRA ON",
        "LONG HO",
        "MANG THIT",
    ],
}


# COVA VISA_TYPE "Other" (resources/data-web.json). Both regions: visaType of
# SavePreviousTravelInfo when the only earlier Chinese document is a residence
# permit (外国人居留许可), no old Chinese visa.
CHINA_RESIDENCE_PERMIT_VISA_TYPE = "722036"

ALLOWED_CHINA_VISA_TYPES = {
    CHINA_RESIDENCE_PERMIT_VISA_TYPE,
    "L",
    "M",
    "F",
    "Z",
    "X1",
    "X2",
    "S1",
    "S2",
    "Q1",
    "Q2",
    "C",
    "D",
    "G",
    "R",
}

L_30_HOTEL_INFO = [
    {
        "place_city": "BEIJING",
        "iata_code": "PEK",
        "name": "GreenTree Inn Beijing East Yizhuang District Second Kechuang Street Express Hotel",
        "address": "No.17 Second Kechuang Street, Daxing District, Beijing, Daxing, Beijing, 100023, Trung Quốc",
        "city": "BJ",
        "arrivalCounty": "110115",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "15944417395",
        "inviteProvince": "BJ",
        "documentName": "GreenTree_Inn_Beejin.docx",
        "citySelectedBox": "BJ",
    },
    {
        "place_city": "SHANGHAI",
        "iata_code": "SHA",
        "arrive_id": 2,
        "departure_id": 2,
        "name": "Holiday Inn Express Shanghai Pujiang Lianhang Road, an IHG Hotel",
        "address": "No. 618, Zhuyuan Road, Pujiang Zhen, Minhang District, Minhang, Shanghai, 200233, Trung Quốc",
        "city": "SH",
        "arrivalCounty": "310112",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "12164117988",
        "inviteProvince": "310112",
        "documentName": "Holiday_Inn_Express_ShangHai.docx",
        "citySelectedBox": "SH",
    },
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "Lanvande Hotel Guangzhou Eastxiaonan subway station",
        "address": "No.713 Sorth South Jiang Nan Road Guangzhou, China, Hai Zhu, GuangZhou, 510000, Trung Quốc",
        "city": "CAN1",
        "arrivalCounty": "440105",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "12083931111",
        "inviteProvince": "440105",
        "documentName": "Lanvande_Hotel_GzuangChau.docx",
        "citySelectedBox": "CAN1",
    },
]
# South (HCMC) only has L30, which runs like the north L15 (one hotel, same
# dates) but with one of these hotels, picked at random. Price fields fill the
# hotel_mien_nam_L30_*.docx templates.
SOUTH_L30_HOTEL_INFO = [
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "Guangzhou Yashe Smart Hotel Apartment",
        "address": "1F, Huayu Plaza, No. 183, Longkou West Road, Tianhe District, Guangzhou, Tianhe, Guangzhou, 510635, China",
        "city": "CAN",
        "arrivalCounty": "440106",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "13926285957",
        "inviteProvince": "GD",
        "documentName": "hotel_mien_nam_L30_1.docx",
        "citySelectedBox": "CAN1",
        # Random per booking within these ranges so files are not identical.
        "price_per_night_usd": (44, 50),
        "usd_to_cny": (6.86, 6.92),
    },
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "Longxiang intelligent Hotel",
        "address": "No. 34, Longkou West Road, Tianhe District, Guangzhou, Tianhe, Guangzhou, 510635, China",
        "city": "CAN",
        "arrivalCounty": "440106",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "17675755898",
        "inviteProvince": "GD",
        "documentName": "hotel_mien_nam_L30_2.docx",
        "citySelectedBox": "CAN1",
        "price_per_night_usd": (34, 39),
        "usd_to_cny": (6.90, 7.00),
    },
]
L_15_HOTEL_OUTPUT_PATH = "chung\\khach_san"
L_15_TICKET_OUTPUT_PATH = "chung\\ve_may_bay"
L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH = "chung\\xac_nhan_tu_trung_tam_visa"

L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH = "chung\\2_trang_ho_chieu_trang"
L_15_BANK_STATEMENT_OUTPUT_PATH = "chung\\sao_ke_ngan_hang"
L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH = (
    "lich_su_xuat_canh\\da_tung_di_nuoc_ngoai\\visa_cac_nuoc_khac_anh_ho_chieu"
)
L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH = (
    "lich_su_xuat_canh\\da_tung_di_nuoc_ngoai\\visa_trung_quoc_cu"
)
# Old passport folder (n8n), file names carry the issue date:
# - ho_chieu_cu_<issue date>_<n>: biodata page of a passport other than the
#   current one, the most recently issued (WF-06);
# - visa_cu_<issue date>_<n>: old Chinese visa whose passport number is not
#   the current passport's (WF-09).
# South: one of each (the most recent) goes to "old passport within five
# years", and these visas go nowhere else. North (no such category): the
# visas go with the other old Chinese visa photos.
OLD_PASSPORT_CHINA_VISA_OUTPUT_PATH = (
    "lich_su_xuat_canh\\da_tung_di_nuoc_ngoai\\visa_trung_quoc_ho_chieu_cu"
)
OLD_PASSPORT_PAGE_PREFIX = "ho_chieu_cu"
OLD_PASSPORT_VISA_PREFIX = "visa_cu"

# Chinese residence permit photos (n8n WF-09), both regions: uploaded to
# "other documents" after the files already there.
CHINA_RESIDENCE_PERMIT_OUTPUT_PATH = (
    "lich_su_xuat_canh\\da_tung_di_nuoc_ngoai\\giay_cu_tru_trung_quoc"
)

L_15_NEVER_TRAVELED_EMPTY_PASSPORT_OUTPUT_PATH = (
    "lich_su_xuat_canh\\chua_tung_di_ho_chieu_trang"
)

# L15 / L30 (both regions): other documents of the applicant, files lkhac_1..lkhac_n put
# there by n8n (WF-04 group visit_other_document); uploaded to OTHER_MATERIALS.
L_KHAC_OUTPUT_PATH = "chung\\khac"
# M (both regions): same folder, files mkhac_1..mkhac_n (n8n WF-04, visit_visa_kind M).
# North: after the empty passport and other-visa photos, only into slots still free.
# South: "other documents" _2.._4.
M_KHAC_OUTPUT_PATH = L_KHAC_OUTPUT_PATH

L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH = (
    "lich_su_xuat_canh\\chua_tung_di_ho_chieu_trang\\giay_cu_tru"
)

L_15_UNDER_18_DOCUMENTS_OUTPUT_PATH = "duoi_18_tuoi\\giay_to_cho_nguoi_duoi_18"

L_15_AUTHORIZATION_LETTER_OUTPUT_PATH = "duoi_18_tuoi\\giay_uy_quyen"
L_15_TRAVEL_PLAN_OUTPUT_PATH = "lich_trinh_du_lich"
TRAVEL_PLAN_21D = "Init_goc.docx"
TRAVEL_PLAN_SOUTH = "Init_MN_goc.docx"  # South only: one-hotel Guangzhou trip

Q1_THU_MOI_OUTPUT_PATH = "tham-than\\thumoi"
Q1_CCCD_NGUOI_MOI_OUTPUT_PATH = "tham-than\\cccd"
Q1_CHUNG_MINH_QUAN_HE_OUTPUT_PATH = "tham-than\\quan-he"
Q1_TAI_LIEU_KHAC_OUTPUT_PATH = "tham-than\\khac"

Q2_THU_MOI_OUTPUT_PATH = "tham-than\\thumoi"
Q2_CCCD_NGUOI_MOI_OUTPUT_PATH = "tham-than\\cccd"
Q2_CHUNG_MINH_QUAN_HE_OUTPUT_PATH = "tham-than\\quan-he"
Q2_TAI_LIEU_KHAC_OUTPUT_PATH = "tham-than\\khac"
# Q1 / Q2 (both regions): the applicant's own invitation letter (n8n puts qthumoi_* files in
# tham-than\thumoi). When there is one it is uploaded; the letter made
# from the template is still generated, renamed <name>_backup.pdf and pushed to R2.
Q_OWN_THU_MOI_PREFIX = "qthumoi"
Q_GENERATED_BACKUP_SUFFIX = "_backup"

S2_THU_MOI_OUTPUT_PATH = "tham-than\\thu-moi"
# S2 (both regions): letter generated from S2_Template_MN.docx, saved in
# S2_THU_MOI_OUTPUT_PATH (and on R2) under this name. A letter the applicant
# put in that folder is uploaded first; this one only when there is none.
S2_GENERATED_THU_MOI_NAME = "thumoi_generate"
S2_CCCD_NGUOI_MOI_OUTPUT_PATH = "tham-than\\cccd"
S2_CHUNG_MINH_QUAN_HE_OUTPUT_PATH = "tham-than\\quan-he"
S2_TAI_LIEU_KHAC_OUTPUT_PATH = "tham-than\\khac"

DOANH_NGHIEP_THU_MOI_OUTPUT_PATH = "doanh-nghiep\\thu-moi"
DOANH_NGHIEP_QUYET_DINH_OUTPUT_PATH = "doanh-nghiep\\quyet-dinh"
# Business registrations: the Chinese inviting company and the Vietnamese
# company, one folder each. The old shared folder is only a North fallback.
DOANH_NGHIEP_DANG_KY_TQ_OUTPUT_PATH = "doanh-nghiep\\dangky-tq"
DOANH_NGHIEP_DANG_KY_VN_OUTPUT_PATH = "doanh-nghiep\\dangky-vn"
DOANH_NGHIEP_DANG_KY_OUTPUT_PATH = "doanh-nghiep\\dangky"

F_THU_MOI_OUTPUT_PATH = "du-hoc\\thu-moi"
F_QUYET_DINH_DU_HOC_OUTPUT_PATH = "du-hoc\\quyet-dinh"
F_TAI_LIEU_KHAC_OUTPUT_PATH = "du-hoc\\khac"
X_GIAY_BAO_NHAP_HOC_OUTPUT_PATH = "du-hoc\\nhap-hoc"
X_JW_OUTPUT_PATH = "du-hoc\\jw"


WEEK_SKIP_BY_TYPE = {"L15": random.randint(4, 6), "L30": random.randint(9, 11)}
WEEK_SKIP_BY_TYPE["M"] = WEEK_SKIP_BY_TYPE["L30"]
WEEK_SKIP_BY_TYPE["M30"] = WEEK_SKIP_BY_TYPE["L30"]
WEEK_SKIP_BY_TYPE["M90"] = WEEK_SKIP_BY_TYPE["L30"]
WEEK_SKIP_BY_TYPE["Q"] = WEEK_SKIP_BY_TYPE["Q1"] = WEEK_SKIP_BY_TYPE["Q2"] = 25
WEEK_SKIP_BY_TYPE["F"] = WEEK_SKIP_BY_TYPE["L30"]
WEEK_SKIP_BY_TYPE["X1"] = WEEK_SKIP_BY_TYPE["X2"] = WEEK_SKIP_BY_TYPE["F"]
WEEK_SKIP_BY_TYPE["S2"] = WEEK_SKIP_BY_TYPE["Q2"]

UNDER_18_HOTEL_INFO = [
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "Nanxing Hotel (Nanxing Hotel)",
        "address": "5th Floor, No. 158, Heguang Road, Tianhe District, Guangzhou City, Guangdong Province, Tianhe",
        "city": "CAN",
        "arrivalCounty": "440106",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "118928746347",
        "inviteProvince": "GD",
        "documentName": "Nanxing_hotel.docx",
        "citySelectedBox": "CAN1",
    },
]
L_15_HOTEL_INFO = [
    # Pazhou Exhibition
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "L-Magic Design hotel ( L-Magic 设计酒店)",
        "address": "No. 31, Tianhui Building, Jiangnan East Road, Haizhu District, Guangzhou, Guangdong Province, Guangzhou, 123456, Trung Quốc 广东省广州市海珠区江南东路天汇大厦31号, 广州市",
        "city": "CAN",
        "arrivalCounty": "440105",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "118924163387",
        "inviteProvince": "GD",
        "documentName": "L_Magic_Design_hotel.docx",
        "citySelectedBox": "CAN1",
    },
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "Hantao AI Select International Apartment",
        "address": "Room 1018 Zhongdingminghui (Middle Tower), No 76 Feng Le Road, Huangpu District, Guangzhou, Guangdong, China, Huang Pu, Guangzhou, 510799, China",
        "city": "CAN",
        "arrivalCounty": "440112",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "115920187600",
        "inviteProvince": "GD",
        "documentName": "hantao_hotel.docx",
        "citySelectedBox": "CAN1",
    },
    {
        "place_city": "GUANGZHOU",
        "iata_code": "CAN",
        "name": "Pazhou Exhibition",
        "address": " 16th Floor, Reception Room, Huijin International Financial Center, Guangzhou City, Guangdong",
        "city": "CAN",
        "arrivalCounty": "440106",
        "relationship": "KHACH SAN",
        "districtCounty": "",
        "invitePhoneNumber": "113751794679",
        "inviteProvince": "GD",
        "documentName": "Pazhou_Exhibition_Huanzpu_GzuangChau.docx",
        "citySelectedBox": "CAN1",
    },
]

FLIGHT_TEMPLATE = {
    "L15": [
        {
            "name": "VE_MAY_BAY_L15_B_Jet.docx",
            "prefix_flight_text": "CZ",
            "prefix_number": "83",
        },
        {"name": "Ve_VN_Air.docx", "prefix_flight_text": "VN", "prefix_number": "05"},
    ],
    "L30": [
        {
            "name": "VE_MAY_BAY_L15_B_Jet.docx",
            "prefix_flight_text": "CZ",
            "prefix_number": "83",
        },
        {"name": "Ve_VN_Air.docx", "prefix_flight_text": "VN", "prefix_number": "05"},
    ],
}
FLIGHT_TEMPLATE["M"] = FLIGHT_TEMPLATE["L30"]
FLIGHT_TEMPLATE["M90"] = FLIGHT_TEMPLATE["L30"]
# South (HCMC): China Southern SGN <-> CAN ticket, 3-digit flight numbers CZ 3xx.
SOUTH_FLIGHT_TEMPLATE = [
    {
        "name": "ve_MAY_BAY_Mien_NAM.docx",
        "prefix_flight_text": "CZ",
        "prefix_number": "3",
    },
]

# ---------------------------------------------------------------------------
# Upload to COVA
#
# UPLOAD_FILE_CODE_BY_VISA_TYPE: the material slots of each visa form.
# UPLOAD_CONFIG: which local folders fill those slots.
# Both are keyed by visa type, then doc_type; VisaProfile.upload_plan() joins
# them. Every visa type has its own complete entry: a type never reads another
# type's table. What is shared are the named MAT_* categories and the folder
# constants above.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CovaMaterial:
    """One upload category of a COVA form; its slots are ``<code>_1``, ``<code>_2``..."""

    category_code: str
    code: str

    def slots(self, *numbers: int) -> list[dict[str, str]]:
        return [
            {"categoryCode": self.category_code, "materialCode": f"{self.code}_{n}"}
            for n in numbers
        ]


# Same category on every form that has it.
MAT_PASSPORT_BLANK_PAGES = CovaMaterial("22025070216180808782737", "mfa-017")
MAT_RESIDENCE_CERTIFICATE = CovaMaterial(
    "22025062114073725280378", "mfa-030"
)  # hukou / CT07 / employment letter
MAT_PREV_CHINESE_VISA = CovaMaterial("22025062114131912554297", "mfa-033")
MAT_BANK_STATEMENT = CovaMaterial("12025062216413672273869", "mfa-007")
MAT_OTHER_COUNTRY_VISAS = CovaMaterial("12025062114213765489140", "mfa-011")
MAT_UNDER_18_DOCUMENTS = CovaMaterial("22026072917255869849620", "mfa-039")
MAT_ITINERARY_IN_CHINA = CovaMaterial("12025062019595907456262", "mfa-004")
MAT_FLIGHT_TICKET = CovaMaterial("12025062020000706552852", "mfa-003")
MAT_HOTEL_RESERVATION = CovaMaterial("12025063014542307352106", "mfa-002")
# Known categories not uploaded by any visa type yet.
MAT_PROOF_OF_LEGAL_STAY = CovaMaterial("22025062114095544389381", "mfa-031")
MAT_EX_CHINESE_PREV_PASSPORT_OR_VISA = CovaMaterial(
    "22025062418014204043091", "mfa-036"
)

# L - tourism
MAT_L_OTHER_DOCUMENTS = CovaMaterial(
    "12025062114211484037531", "mfa-044"
)  # _5 = visa center confirmation
# M - business
MAT_M_OTHER_DOCUMENTS = CovaMaterial(
    "12025062114365564197636", "mfa-053"
)  # _1 = visa center confirmation
MAT_M_INVITATION_LETTER = CovaMaterial("12026072917273869111112", "mfa-049")
MAT_M_ASSIGNMENT_DECISION = CovaMaterial("12025062114271519280895", "mfa-050")
MAT_M_BUSINESS_REGISTRATION = CovaMaterial("12025062114301276922307", "mfa-051")
# Q1 / Q2 - family visit. Their residence certificate slot uses the same
# category as Q2's relationship certification (as found on the forms).
MAT_Q_RESIDENCE_CERTIFICATE = CovaMaterial("12025062115232232717451", "mfa-030")
MAT_Q1_INVITATION_LETTER = CovaMaterial("12025062115033600751835", "mfa-070")
MAT_Q1_INVITER_ID = CovaMaterial("12025062115051305548199", "mfa-071")
MAT_Q1_RELATIONSHIP_PROOF = CovaMaterial("12025062115240751955592", "mfa-073")
MAT_Q1_OTHER_DOCUMENTS = CovaMaterial("12025062115165388661358", "mfa-085")
MAT_Q2_INVITATION_LETTER = CovaMaterial("12025062115191056099712", "mfa-091")
MAT_Q2_INVITER_ID = CovaMaterial("12025062115202108210397", "mfa-092")
MAT_Q2_RELATIONSHIP_PROOF = CovaMaterial("12025062115232232717451", "mfa-094")
MAT_Q2_OTHER_DOCUMENTS = CovaMaterial("12025062115255295051217", "mfa-099")
# F - exchange / study visit
MAT_F_INVITATION_LETTER = CovaMaterial("12026072917284901619425", "mfa-061")
MAT_F_STUDY_DECISION = CovaMaterial("12025062114560885950076", "mfa-062")
MAT_F_OTHER_DOCUMENTS = CovaMaterial("12025062115000341540359", "mfa-065")
# X1 / X2 - study
MAT_X1_ADMISSION_NOTICE = CovaMaterial("12025062116113060399385", "mfa-155")
MAT_X1_JW_FORM = CovaMaterial("12025062116141116750122", "mfa-164")
MAT_X1_OTHER_DOCUMENTS = CovaMaterial("12025062116171641916688", "mfa-165")
MAT_X2_ADMISSION_DOCUMENTS = CovaMaterial(
    "12025062116191142931178", "mfa-169"
)  # _1 admission notice, _2 JW form
MAT_X2_OTHER_DOCUMENTS = CovaMaterial("12025062116215851186649", "mfa-172")
# S2 - foreigner's family member / personal matters
MAT_S2_INVITATION_LETTER = CovaMaterial("12025062115424944966353", "mfa-122")
MAT_S2_INVITER_PASSPORT_AND_PERMIT = CovaMaterial("12025062115452102589065", "mfa-123")
MAT_S2_RELATIONSHIP_PROOF = CovaMaterial("12025062115515363163065", "mfa-125")
# North S2: second slot for the inviter's papers, filled with smoi_1, smoi_2.
MAT_S2_INVITER_DOCS_2 = CovaMaterial("12025062115533673091414", "mfa-128")
MAT_S2_OTHER_DOCUMENTS = CovaMaterial("12025062115571999891100", "mfa-134")


# Material slots per visa type: {visa_type: {group: {doc_type: slots}}}.
# Files are uploaded into the slots in this order.
UploadCodes = dict[str, dict[str, dict[str, list[dict[str, str]]]]]
UPLOAD_FILE_CODE_NORTH: UploadCodes = {
    "L15": {
        "COMMON": {
            "FLIGHT_TICKET": MAT_FLIGHT_TICKET.slots(1),
            "HOTEL_RESERVATION_WITH_PAYMENT": MAT_HOTEL_RESERVATION.slots(1, 2, 3),
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "BANK_STATEMENT": MAT_BANK_STATEMENT.slots(1, 2, 3, 4),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "OTHER_MATERIALS": MAT_L_OTHER_DOCUMENTS.slots(1, 2, 3, 4),
            "VISA_CENTER_CONFIRMATION": MAT_L_OTHER_DOCUMENTS.slots(5),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1, 2),
            "UNDER_18": MAT_UNDER_18_DOCUMENTS.slots(1, 2, 3, 4, 5),
            "OTHER_COUNTRY_VISAS": MAT_OTHER_COUNTRY_VISAS.slots(1, 2, 3),
        },
    },
    "L30": {
        "COMMON": {
            "FLIGHT_TICKET": MAT_FLIGHT_TICKET.slots(1),
            "HOTEL_RESERVATION_WITH_PAYMENT": MAT_HOTEL_RESERVATION.slots(1, 2, 3),
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "BANK_STATEMENT": MAT_BANK_STATEMENT.slots(1, 2, 3, 4),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "OTHER_MATERIALS": MAT_L_OTHER_DOCUMENTS.slots(1, 2, 3, 4),
            "VISA_CENTER_CONFIRMATION": MAT_L_OTHER_DOCUMENTS.slots(5),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1, 2),
            "UNDER_18": MAT_UNDER_18_DOCUMENTS.slots(1, 2, 3, 4, 5),
            "OTHER_COUNTRY_VISAS": MAT_OTHER_COUNTRY_VISAS.slots(1, 2, 3),
            "ITINERARY_IN_CHINA": MAT_ITINERARY_IN_CHINA.slots(1),
        },
    },
    "M": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "BANK_STATEMENT": MAT_BANK_STATEMENT.slots(1, 2, 3, 4),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "OTHER_MATERIALS": MAT_M_OTHER_DOCUMENTS.slots(2, 3, 4, 5),
            "VISA_CENTER_CONFIRMATION": MAT_M_OTHER_DOCUMENTS.slots(1),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1, 2),
            "UNDER_18": MAT_UNDER_18_DOCUMENTS.slots(1, 2, 3, 4, 5),
            "OTHER_COUNTRY_VISAS": MAT_OTHER_COUNTRY_VISAS.slots(1, 2, 3),
            "ITINERARY_IN_CHINA": MAT_ITINERARY_IN_CHINA.slots(1),
            "THU_MOI": MAT_M_INVITATION_LETTER.slots(1),
            "QUYET_DINH": MAT_M_ASSIGNMENT_DECISION.slots(1),
            "DANG_KY_DOANH_NGHIEP": MAT_M_BUSINESS_REGISTRATION.slots(1, 2),
        },
    },
    "Q1": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_Q_RESIDENCE_CERTIFICATE.slots(4),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1),
            "THU_MOI": MAT_Q1_INVITATION_LETTER.slots(1),
            "CCCD_NGUOI_MOI": MAT_Q1_INVITER_ID.slots(1, 2),
            "CHUNG_MINH_QUAN_HE": MAT_Q1_RELATIONSHIP_PROOF.slots(1, 2, 3, 4),
            # _1: visa center confirmation, then up to 4 files of tham-than\khac.
            "OTHER_MATERIALS": MAT_Q1_OTHER_DOCUMENTS.slots(1, 2, 3, 4, 5),
            "UNDER_18": MAT_UNDER_18_DOCUMENTS.slots(1, 2, 3, 4, 5),
        },
    },
    "Q2": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1),
            "THU_MOI": MAT_Q2_INVITATION_LETTER.slots(1),
            "CCCD_NGUOI_MOI": MAT_Q2_INVITER_ID.slots(1, 2),
            # _1 optional, _2 _3 _4 required: filled by file count (qcm_slots).
            "CHUNG_MINH_QUAN_HE": MAT_Q2_RELATIONSHIP_PROOF.slots(1, 2, 3, 4),
            # _1: visa center confirmation, then up to 4 files of tham-than\khac.
            "OTHER_MATERIALS": MAT_Q2_OTHER_DOCUMENTS.slots(1, 2, 3, 4, 5),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_Q_RESIDENCE_CERTIFICATE.slots(4),
            "UNDER_18": MAT_UNDER_18_DOCUMENTS.slots(1, 2, 3, 4, 5),
        },
    },
    "F": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1, 2),
            "THU_MOI": MAT_F_INVITATION_LETTER.slots(1),
            "QUYET_DINH_DU_HOC": MAT_F_STUDY_DECISION.slots(1),
            "OTHER_MATERIALS": MAT_F_OTHER_DOCUMENTS.slots(1, 2, 3, 4),
        },
    },
    "X1": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1, 2),
            "GIAY_BAO_NHAP_HOC": MAT_X1_ADMISSION_NOTICE.slots(1),
            "JW": MAT_X1_JW_FORM.slots(1),
            "OTHER_MATERIALS": MAT_X1_OTHER_DOCUMENTS.slots(1, 2, 3, 4),
        },
    },
    "X2": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1, 2),
            "GIAY_BAO_NHAP_HOC": MAT_X2_ADMISSION_DOCUMENTS.slots(1),
            "JW": MAT_X2_ADMISSION_DOCUMENTS.slots(2),
            "OTHER_MATERIALS": MAT_X2_OTHER_DOCUMENTS.slots(1, 2, 3, 4),
        },
    },
    "S2": {
        "COMMON": {
            "PASSPORT_BLANK_PAGES": MAT_PASSPORT_BLANK_PAGES.slots(1, 2),
            "PREV_CHINESE_VISA": MAT_PREV_CHINESE_VISA.slots(1),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_RESIDENCE_CERTIFICATE.slots(1),
            "THU_MOI": MAT_S2_INVITATION_LETTER.slots(1),
            "CCCD_NGUOI_MOI": MAT_S2_INVITER_PASSPORT_AND_PERMIT.slots(1, 2),
            "CCCD_NGUOI_MOI_2": MAT_S2_INVITER_DOCS_2.slots(1, 2),
            "CHUNG_MINH_QUAN_HE": MAT_S2_RELATIONSHIP_PROOF.slots(1, 2, 3),
            "OTHER_MATERIALS": MAT_S2_OTHER_DOCUMENTS.slots(1, 2, 3),
        },
    },
}

# South (HCMC consulate) forms use their own material codes.
# TODO: only L30 is known so far (from a filled application, so slot counts
# are the uploaded ones); add the other visa types from their material lists.
MAT_SOUTH_PASSPORT_INFO_PAGE = CovaMaterial("22025062618255280352880", "mfa-079")
# Old passport used to travel to China (slot _4).
MAT_SOUTH_RESIDENCE_CERTIFICATE = CovaMaterial("22025062618224586258771", "mfa-097")
MAT_SOUTH_OTHER_DOCUMENTS = CovaMaterial("22025070216133602452066", "mfa-130")
MAT_SOUTH_L_ITINERARY_IN_CHINA = CovaMaterial("12025062616415987523440", "mfa-087")
MAT_SOUTH_L_FLIGHT_TICKET = CovaMaterial("12025062616424538491658", "mfa-088")
MAT_SOUTH_L_HOTEL_RESERVATION = CovaMaterial("12025062616431978476716", "mfa-089")
# Old passport within five years (every South form, 5 slots): _1 the old
# passport's biodata page, _2 one old Chinese visa from it; _3.._5 by hand.
MAT_SOUTH_OLD_PASSPORT = CovaMaterial("22025062618250312540888", "mfa-079")
# M - business.
MAT_SOUTH_M_INVITATION_LETTER = CovaMaterial("12025062617011389841743", "mfa-057")
MAT_SOUTH_M_CHINA_BUSINESS_REGISTRATION = CovaMaterial(
    "12025062617021236736326", "mfa-105"
)
MAT_SOUTH_M_ASSIGNMENT_DECISION = CovaMaterial("12025062617024509363425", "mfa-108")
MAT_SOUTH_M_VN_BUSINESS_REGISTRATION = CovaMaterial(
    "12025062617032656175842", "mfa-111"
)
# Q1 - family reunion. The three share mfa-012; the category tells them apart.
MAT_SOUTH_Q1_INVITATION_LETTER = CovaMaterial("12025062617103405430938", "mfa-012")
MAT_SOUTH_Q1_INVITER_ID = CovaMaterial("12025062617162059612389", "mfa-012")
MAT_SOUTH_Q1_RELATIONSHIP_PROOF = CovaMaterial("12025062617242615028456", "mfa-012")
# Guardian relationship (under 18), used by L30 and Q1: _1 birth certificate
# (duoi18_ks), _2,_3 guardian's passport / ID (duoi18_dc1, duoi18_dc2).
MAT_SOUTH_GUARDIAN_RELATIONSHIP = CovaMaterial(
    "22025062618301525858044", "mfa-079"
)
# Q2 - short family visit. No relationship category: the proof goes in slots
# _3.._5 of the invitation letter category (as labelled on the form).
MAT_SOUTH_Q2_INVITER_ID = CovaMaterial("12025062617342103276497", "mfa-015")
MAT_SOUTH_Q2_INVITATION_LETTER = CovaMaterial("12025062617423948560682", "mfa-015")
# S2 - foreigner's family member. One slot each, all mfa-020.
MAT_SOUTH_S2_INVITER_RESIDENCE_PERMIT = CovaMaterial(
    "12025062617530813461597", "mfa-020"
)
MAT_SOUTH_S2_INVITATION_LETTER = CovaMaterial("12025062617543110673775", "mfa-020")
MAT_SOUTH_S2_RELATIONSHIP_PROOF = CovaMaterial("12025062617562957535303", "mfa-020")
# F - exchange / study visit. One category: _1,_2 invitation letter,
# _3,_4 dispatch letter (decision) from the Vietnamese unit.
MAT_SOUTH_F_INVITATION_AND_DECISION = CovaMaterial(
    "12025062617062816111097", "mfa-009"
)
# X1 - study > 180 days. Both share mfa-026; the category tells them apart.
MAT_SOUTH_X1_JW_FORM = CovaMaterial("12025062618100128852529", "mfa-026")
MAT_SOUTH_X1_ADMISSION_NOTICE = CovaMaterial("12025062618104340090025", "mfa-026")
# X2 - study <= 180 days. One category: _1,_2 admission letter, _3 DQ form.
MAT_SOUTH_X2_ADMISSION_DOCUMENTS = CovaMaterial("12025062618120381389886", "mfa-028")

UPLOAD_FILE_CODE_SOUTH: UploadCodes = {
    "L30": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # Same material as the passport page: _1 is the passport. Slots
            # _2.._7: old Chinese visa photos, then other countries' visa
            # photos right after the last one (see the South UPLOAD_CONFIG).
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(2, 3, 4, 5, 6, 7),
            "FLIGHT_TICKET": MAT_SOUTH_L_FLIGHT_TICKET.slots(1),
            "HOTEL_RESERVATION_WITH_PAYMENT": MAT_SOUTH_L_HOTEL_RESERVATION.slots(1),
            "ITINERARY_IN_CHINA": MAT_SOUTH_L_ITINERARY_IN_CHINA.slots(1),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            "OTHER_MATERIALS": MAT_SOUTH_OTHER_DOCUMENTS.slots(1),
            "GUARDIAN_DOCUMENTS": MAT_SOUTH_GUARDIAN_RELATIONSHIP.slots(1, 2, 3),
        },
    },
    "M": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            # "Other documents": _1 visa center confirmation, _2.._4 mkhac_*.
            "VISA_CENTER_CONFIRMATION": MAT_SOUTH_OTHER_DOCUMENTS.slots(1),
            "OTHER_MATERIALS": MAT_SOUTH_OTHER_DOCUMENTS.slots(2, 3, 4),
            "THU_MOI": MAT_SOUTH_M_INVITATION_LETTER.slots(1, 2),
            "DANG_KY_DOANH_NGHIEP_TQ": MAT_SOUTH_M_CHINA_BUSINESS_REGISTRATION.slots(
                1, 2, 3
            ),
            "QUYET_DINH": MAT_SOUTH_M_ASSIGNMENT_DECISION.slots(1, 2, 3),
            "DANG_KY_DOANH_NGHIEP_VN": MAT_SOUTH_M_VN_BUSINESS_REGISTRATION.slots(
                1, 2, 3
            ),
        },
    },
    "Q1": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            "THU_MOI": MAT_SOUTH_Q1_INVITATION_LETTER.slots(1, 2, 3),
            # Inviter ID category: _1 inviter ID, _2 invitation letter (same
            # file as THU_MOI _1), _3 relationship proof (qcm_* files).
            "CCCD_NGUOI_MOI": MAT_SOUTH_Q1_INVITER_ID.slots(1),
            "CCCD_NGUOI_MOI_THU_MOI": MAT_SOUTH_Q1_INVITER_ID.slots(2),
            "CCCD_NGUOI_MOI_QUAN_HE": MAT_SOUTH_Q1_INVITER_ID.slots(3),
            # One merged PDF of tham-than\quan-he.
            "CHUNG_MINH_QUAN_HE": MAT_SOUTH_Q1_RELATIONSHIP_PROOF.slots(1),
            "GUARDIAN_DOCUMENTS": MAT_SOUTH_GUARDIAN_RELATIONSHIP.slots(1, 2, 3),
            # _1: visa center confirmation, then up to 5 files of tham-than\khac.
            "OTHER_MATERIALS": MAT_SOUTH_OTHER_DOCUMENTS.slots(1, 2, 3, 4, 5, 6),
        },
    },
    "Q2": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            # Inviter ID category (as South Q1): _1 inviter ID (merged PDF),
            # _2 invitation letter (same file as THU_MOI _1), _3 relationship
            # proof (qcm_* files, merged PDF).
            "CCCD_NGUOI_MOI": MAT_SOUTH_Q2_INVITER_ID.slots(1),
            "CCCD_NGUOI_MOI_THU_MOI": MAT_SOUTH_Q2_INVITER_ID.slots(2),
            "CCCD_NGUOI_MOI_QUAN_HE": MAT_SOUTH_Q2_INVITER_ID.slots(3),
            # Invitation letter category: _1(,_2) letter, _3 the letter again
            # (3 places with the letter: here _1 and _3, inviter ID _2).
            "THU_MOI": MAT_SOUTH_Q2_INVITATION_LETTER.slots(1, 2),
            "THU_MOI_3": MAT_SOUTH_Q2_INVITATION_LETTER.slots(3),
            # _1: visa center confirmation, then up to 5 files of tham-than\khac.
            "OTHER_MATERIALS": MAT_SOUTH_OTHER_DOCUMENTS.slots(1, 2, 3, 4, 5, 6),
            # Under 18: every file of the under-18 folder (as North Q1 / Q2).
            "UNDER_18": MAT_UNDER_18_DOCUMENTS.slots(1, 2, 3, 4, 5),
        },
    },
    "S2": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            "CCCD_NGUOI_MOI": MAT_SOUTH_S2_INVITER_RESIDENCE_PERMIT.slots(1),
            "THU_MOI": MAT_SOUTH_S2_INVITATION_LETTER.slots(1),
            "CHUNG_MINH_QUAN_HE": MAT_SOUTH_S2_RELATIONSHIP_PROOF.slots(1),
            # _1: visa center confirmation, then up to 5 files of tham-than\khac.
            "OTHER_MATERIALS": MAT_SOUTH_OTHER_DOCUMENTS.slots(1, 2, 3, 4, 5, 6),
        },
    },
    "F": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            "THU_MOI": MAT_SOUTH_F_INVITATION_AND_DECISION.slots(1, 2),
            "QUYET_DINH_DU_HOC": MAT_SOUTH_F_INVITATION_AND_DECISION.slots(3, 4),
            # Other countries' visa photos already go to mfa-079 above.
            "VISA_CENTER_CONFIRMATION": MAT_SOUTH_OTHER_DOCUMENTS.slots(1),
        },
    },
    "X1": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            "GIAY_BAO_NHAP_HOC": MAT_SOUTH_X1_ADMISSION_NOTICE.slots(1, 2),
            "JW": MAT_SOUTH_X1_JW_FORM.slots(1, 2, 3),
            # Other countries' visa photos already go to mfa-079 above.
            "VISA_CENTER_CONFIRMATION": MAT_SOUTH_OTHER_DOCUMENTS.slots(1),
        },
    },
    "X2": {
        "COMMON": {
            "PASSPORT_INFO_PAGE": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(1),
            # _2.._8: old Chinese visa photos, then other countries' visa photos.
            "PREV_CHINESE_VISA": MAT_SOUTH_PASSPORT_INFO_PAGE.slots(
                2, 3, 4, 5, 6, 7, 8
            ),
            "HUKOU_OR_EMPLOYMENT_LETTER": MAT_SOUTH_RESIDENCE_CERTIFICATE.slots(
                1, 2, 3, 4
            ),
            "GIAY_BAO_NHAP_HOC": MAT_SOUTH_X2_ADMISSION_DOCUMENTS.slots(1, 2),
            "JW": MAT_SOUTH_X2_ADMISSION_DOCUMENTS.slots(3),
            # Other countries' visa photos already go to mfa-079 above.
            "VISA_CENTER_CONFIRMATION": MAT_SOUTH_OTHER_DOCUMENTS.slots(1),
        },
    },
}

# Chinese residence permit (both regions): the "other documents" slot right
# after the last one each form already fills.
# North: L15, L30 _1.._5; M _1.._5; Q1, Q2 _1.._5; F, X1, X2 _1.._4; S2 _1.._3.
# South: L30 _1; F, X1, X2 _1 visa center confirmation; M _1 + mkhac_ _2.._4;
# Q1, Q2, S2 _1.._6.
_CHINA_RESIDENCE_PERMIT_SLOT: dict[str, dict[str, tuple[CovaMaterial, int]]] = {
    REGION_NORTH: {
        "L15": (MAT_L_OTHER_DOCUMENTS, 6),
        "L30": (MAT_L_OTHER_DOCUMENTS, 6),
        "M": (MAT_M_OTHER_DOCUMENTS, 6),
        "Q1": (MAT_Q1_OTHER_DOCUMENTS, 6),
        "Q2": (MAT_Q2_OTHER_DOCUMENTS, 6),
        "F": (MAT_F_OTHER_DOCUMENTS, 5),
        "X1": (MAT_X1_OTHER_DOCUMENTS, 5),
        "X2": (MAT_X2_OTHER_DOCUMENTS, 5),
        "S2": (MAT_S2_OTHER_DOCUMENTS, 4),
    },
    REGION_SOUTH: {
        "L30": (MAT_SOUTH_OTHER_DOCUMENTS, 2),
        "M": (MAT_SOUTH_OTHER_DOCUMENTS, 5),
        "Q1": (MAT_SOUTH_OTHER_DOCUMENTS, 7),
        "Q2": (MAT_SOUTH_OTHER_DOCUMENTS, 7),
        "S2": (MAT_SOUTH_OTHER_DOCUMENTS, 7),
        "F": (MAT_SOUTH_OTHER_DOCUMENTS, 2),
        "X1": (MAT_SOUTH_OTHER_DOCUMENTS, 2),
        "X2": (MAT_SOUTH_OTHER_DOCUMENTS, 2),
    },
}
for _region_codes, _region in (
    (UPLOAD_FILE_CODE_NORTH, REGION_NORTH),
    (UPLOAD_FILE_CODE_SOUTH, REGION_SOUTH),
):
    for _code, (_material, _slot) in _CHINA_RESIDENCE_PERMIT_SLOT[_region].items():
        _region_codes[_code]["COMMON"]["CHINA_RESIDENCE_PERMIT"] = _material.slots(
            _slot
        )
for _codes in UPLOAD_FILE_CODE_SOUTH.values():
    # Separate doc types so the visa stays in _2 when there is no passport page.
    _codes["COMMON"]["OLD_PASSPORT_PAGE"] = MAT_SOUTH_OLD_PASSPORT.slots(1)
    _codes["COMMON"]["OLD_PASSPORT_CHINA_VISA"] = MAT_SOUTH_OLD_PASSPORT.slots(2)

UPLOAD_FILE_CODE_BY_REGION: dict[str, UploadCodes] = {
    REGION_NORTH: UPLOAD_FILE_CODE_NORTH,
    REGION_SOUTH: UPLOAD_FILE_CODE_SOUTH,
}
UPLOAD_FILE_CODE_BY_VISA_TYPE: UploadCodes = UPLOAD_FILE_CODE_BY_REGION[REGION]


def _files(
    folder: str,
    limit: int,
    prefix: str = "",
    exclude: tuple[str, ...] = (),
    names: tuple[str, ...] = (),
    newest_first: bool = False,
) -> dict[str, object]:
    """Take up to ``limit`` files from ``folder`` (relative to data_<passport>);
    with ``prefix``, only files whose name starts with it (any case); files
    whose name without extension is in ``exclude`` (any case) are skipped.
    With ``names``, only those files (name without extension, any case), in
    that order; a missing one is skipped. With ``newest_first``, files are
    taken by name, last first (names that carry a yyyy-mm-dd date)."""
    source: dict[str, object] = {"folder": folder, "limit": limit}
    if newest_first:
        source["sort"] = "name_desc"
    if prefix:
        source["prefix"] = prefix
    if exclude:
        source["exclude"] = list(exclude)
    if names:
        source["names"] = list(names)
    return source


# North: every file of the under-18 folder, by name (duoi18_pay, duoi18_tt1..N;
# duoi18_ks / dc1 / dc2 are uploaded like any tt file).
def _under_18_files() -> dict[str, object]:
    return _files(L_15_UNDER_18_DOCUMENTS_OUTPUT_PATH, 5)


def _merged_pdf(name: str, *sources: dict[str, object] | list) -> dict[str, object]:
    """All files of ``sources`` (PDFs or images, by file name) merged into one
    PDF ``name``; nothing when the sources have no file."""
    return {"merge_pdf": list(sources), "name": name}


def _passport_image() -> dict[str, object]:
    """The original passport image (<passport>/passport.png), the file sent to OCR."""
    return {"passport_image": True, "limit": 1}


def _first_nonempty(*sources: dict[str, object] | list) -> dict[str, object]:
    """Files of the first source that has any; the others are skipped.
    A source may be a list of sources, whose files are taken together."""
    return {"first_of": list(sources)}


def _q_letter(folder: str, limit: int) -> dict[str, object]:
    """Q1 / Q2 invitation letter (both regions): the applicant's qthumoi_* files (one
    merged PDF) when there are any, else the letter made from the template."""
    return _first_nonempty(
        _merged_pdf(
            "thu_moi_qthumoi.pdf",
            _files(folder, 100, prefix=Q_OWN_THU_MOI_PREFIX),
        ),
        _files(folder, limit),
    )


def _south_hukou() -> dict[str, object]:
    """South HUKOU_OR_EMPLOYMENT_LETTER (mfa-097): only the first of these that
    has files: old Chinese visa photos, other countries' visa photos, CT07."""
    return _first_nonempty(
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 4),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 4),
        _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 4),
    )


# Local folders filling each doc_type: {visa_type: {doc_type: source | [sources]}}.
# With several sources, files are taken from them in order.
UPLOAD_CONFIG: dict[str, dict[str, object]] = {
    "L15": {
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "BANK_STATEMENT": _files(L_15_BANK_STATEMENT_OUTPUT_PATH, 2),
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "FLIGHT_TICKET": _files(L_15_TICKET_OUTPUT_PATH, 1),
        "HOTEL_RESERVATION_WITH_PAYMENT": _files(L_15_HOTEL_OUTPUT_PATH, 1),
        "OTHER_MATERIALS": [
            # empty passport: 2 slots; lkhac_* (chung\khac, from n8n): 2 slots
            _files(L_15_NEVER_TRAVELED_EMPTY_PASSPORT_OUTPUT_PATH, 2),
            _files(L_KHAC_OUTPUT_PATH, 2),
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
        ],
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        "UNDER_18": _under_18_files(),
        "OTHER_COUNTRY_VISAS": _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    },
    "L30": {
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "BANK_STATEMENT": _files(L_15_BANK_STATEMENT_OUTPUT_PATH, 2),
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "FLIGHT_TICKET": _files(L_15_TICKET_OUTPUT_PATH, 1),
        "HOTEL_RESERVATION_WITH_PAYMENT": _files(L_15_HOTEL_OUTPUT_PATH, 1),
        "OTHER_MATERIALS": [
            # empty passport: 2 slots; lkhac_* (chung\khac, from n8n): 2 slots
            _files(L_15_NEVER_TRAVELED_EMPTY_PASSPORT_OUTPUT_PATH, 2),
            _files(L_KHAC_OUTPUT_PATH, 2),
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
        ],
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        "UNDER_18": _under_18_files(),
        "OTHER_COUNTRY_VISAS": _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
        "ITINERARY_IN_CHINA": _files(L_15_TRAVEL_PLAN_OUTPUT_PATH, 1),
    },
    "M": {
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "BANK_STATEMENT": _files(L_15_BANK_STATEMENT_OUTPUT_PATH, 2),
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "OTHER_MATERIALS": [
            _files(L_15_NEVER_TRAVELED_EMPTY_PASSPORT_OUTPUT_PATH, 4),
            _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
            # mkhac_* (chung\khac): 3 at most, only into slots still free
            _files(M_KHAC_OUTPUT_PATH, 3),
        ],
        "VISA_CENTER_CONFIRMATION": _files(
            L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1
        ),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        "UNDER_18": _under_18_files(),
        # "OTHER_COUNTRY_VISAS": not uploaded for M (photos go to OTHER_MATERIALS)
        "ITINERARY_IN_CHINA": _files(L_15_TRAVEL_PLAN_OUTPUT_PATH, 1),
        "THU_MOI": _files(DOANH_NGHIEP_THU_MOI_OUTPUT_PATH, 1),
        "QUYET_DINH": _files(DOANH_NGHIEP_QUYET_DINH_OUTPUT_PATH, 1),
        # Chinese company in _1, Vietnamese company in _2; companies not
        # re-uploaded yet still have both files in the old dangky folder.
        "DANG_KY_DOANH_NGHIEP": _first_nonempty(
            [
                _files(DOANH_NGHIEP_DANG_KY_TQ_OUTPUT_PATH, 1),
                _files(DOANH_NGHIEP_DANG_KY_VN_OUTPUT_PATH, 1),
            ],
            _files(DOANH_NGHIEP_DANG_KY_OUTPUT_PATH, 2),
        ),
    },
    "Q1": {
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        # qthumoi_* (merged) when the applicant sent one, else the template letter.
        "THU_MOI": _q_letter(Q1_THU_MOI_OUTPUT_PATH, 1),
        "CCCD_NGUOI_MOI": _files(Q1_CCCD_NGUOI_MOI_OUTPUT_PATH, 2),
        # _1.._4 by file count: 4+ -> _1.._4; 1-3 -> _2 _3 _4, repeating files
        # when fewer than 3 (flows/flow_step/step_07_upload_files._qcm_slot_files).
        "CHUNG_MINH_QUAN_HE": {"folder": Q1_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, "qcm_slots": True},
        "OTHER_MATERIALS": [
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
            _files(Q1_TAI_LIEU_KHAC_OUTPUT_PATH, 4),
        ],
        # Every file of the under-18 folder.
        "UNDER_18": _files(L_15_UNDER_18_DOCUMENTS_OUTPUT_PATH, 5),
    },
    "Q2": {
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        # qthumoi_* (merged) when the applicant sent one, else the template letter (as South).
        "THU_MOI": _q_letter(Q2_THU_MOI_OUTPUT_PATH, 1),
        "CCCD_NGUOI_MOI": _files(Q2_CCCD_NGUOI_MOI_OUTPUT_PATH, 2),
        # Same rule as Q1: _1 optional, _2 _3 _4 always filled (see Q1).
        "CHUNG_MINH_QUAN_HE": {"folder": Q2_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, "qcm_slots": True},
        "OTHER_MATERIALS": [
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
            _files(Q2_TAI_LIEU_KHAC_OUTPUT_PATH, 4),
        ],
        # Every file of the under-18 folder.
        "UNDER_18": _files(L_15_UNDER_18_DOCUMENTS_OUTPUT_PATH, 5),
    },
    "F": {
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        "THU_MOI": _files(F_THU_MOI_OUTPUT_PATH, 1),
        "QUYET_DINH_DU_HOC": _files(F_QUYET_DINH_DU_HOC_OUTPUT_PATH, 2),
        "OTHER_MATERIALS": [
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
            _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 2),
        ],
    },
    "X1": {
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        "OTHER_MATERIALS": [
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
            _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 2),
        ],
        "GIAY_BAO_NHAP_HOC": _files(X_GIAY_BAO_NHAP_HOC_OUTPUT_PATH, 1),
        "JW": _files(X_JW_OUTPUT_PATH, 1),
    },
    "X2": {
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        "OTHER_MATERIALS": [
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
            _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 2),
        ],
        "GIAY_BAO_NHAP_HOC": _files(X_GIAY_BAO_NHAP_HOC_OUTPUT_PATH, 1),
        "JW": _files(X_JW_OUTPUT_PATH, 1),
    },
    "S2": {
        "HUKOU_OR_EMPLOYMENT_LETTER": _files(L_15_RESIDENCE_DOCUMENT_OUTPUT_PATH, 1),
        "PASSPORT_BLANK_PAGES": _files(L_15_PASSPORT_EMPTY_PAGES_OUTPUT_PATH, 2),
        "PREV_CHINESE_VISA": _files(
            L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3
        ),
        # North S2: no invitation letter is generated or uploaded (no THU_MOI).
        "CCCD_NGUOI_MOI": _files(S2_CCCD_NGUOI_MOI_OUTPUT_PATH, 2),
        # mfa-128: smoi_1 then smoi_2, by name (the folder also holds smoi_ruot_*).
        "CCCD_NGUOI_MOI_2": [
            _files(S2_CCCD_NGUOI_MOI_OUTPUT_PATH, 1, prefix="smoi_1"),
            _files(S2_CCCD_NGUOI_MOI_OUTPUT_PATH, 1, prefix="smoi_2"),
        ],
        "CHUNG_MINH_QUAN_HE": _files(S2_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, 3),
        "OTHER_MATERIALS": [
            _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
            _files(S2_TAI_LIEU_KHAC_OUTPUT_PATH, 4),
        ],
    },
}
# Every visa type can upload the original passport image; only forms that have
# a PASSPORT_INFO_PAGE slot (South so far) actually use it.
for _visa_config in UPLOAD_CONFIG.values():
    _visa_config["PASSPORT_INFO_PAGE"] = _passport_image()
    # South HUKOU: see _south_hukou (old Chinese visa, other visas, then CT07).
    # The old Chinese visa photos still go to PREV_CHINESE_VISA as well.
    if REGION == REGION_SOUTH:
        # Old Chinese visa (up to 3), then other countries' visas (up to 3)
        # in the next free slots.
        _visa_config["PREV_CHINESE_VISA"] = [
            _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
            _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
        ]
        _visa_config["HUKOU_OR_EMPLOYMENT_LETTER"] = _south_hukou()
# South M has its own complete table (started from the North M one) so it can
# change without touching the North.
UPLOAD_CONFIG_SOUTH_M: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    "VISA_CENTER_CONFIRMATION": _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
    "OTHER_MATERIALS": _files(M_KHAC_OUTPUT_PATH, 3),
    "THU_MOI": _files(DOANH_NGHIEP_THU_MOI_OUTPUT_PATH, 2),
    "DANG_KY_DOANH_NGHIEP_TQ": _files(DOANH_NGHIEP_DANG_KY_TQ_OUTPUT_PATH, 3),
    "QUYET_DINH": _files(DOANH_NGHIEP_QUYET_DINH_OUTPUT_PATH, 3),
    "DANG_KY_DOANH_NGHIEP_VN": _files(DOANH_NGHIEP_DANG_KY_VN_OUTPUT_PATH, 3),
}
# South guardian relationship (L30, Q1), from the under-18 folder:
# duoi18_ks -> _1, duoi18_dc1 -> _2, duoi18_dc2 -> _3. A slot whose named
# file is missing takes the next other file of the folder (by name).
UPLOAD_CONFIG_SOUTH_GUARDIAN: dict[str, object] = {
    "GUARDIAN_DOCUMENTS": {
        "folder": L_15_UNDER_18_DOCUMENTS_OUTPUT_PATH,
        "named_slots": ["duoi18_ks", "duoi18_dc1", "duoi18_dc2"],
    },
}
# South Q1, same idea: started from the North Q1 table.
UPLOAD_CONFIG_SOUTH_Q1: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    "THU_MOI": _q_letter(Q1_THU_MOI_OUTPUT_PATH, 3),
    # One PDF of every file in tham-than\cccd.
    "CCCD_NGUOI_MOI": _merged_pdf(
        "cccd_nguoi_moi.pdf", _files(Q1_CCCD_NGUOI_MOI_OUTPUT_PATH, 100)
    ),
    "CCCD_NGUOI_MOI_THU_MOI": _q_letter(Q1_THU_MOI_OUTPUT_PATH, 1),
    # One PDF of every qcm_* file in tham-than\quan-he.
    "CCCD_NGUOI_MOI_QUAN_HE": _merged_pdf(
        "quan_he_qcm.pdf", _files(Q1_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, 100, prefix="qcm_")
    ),
    # One PDF of every file in tham-than\quan-he (qcm_* included).
    "CHUNG_MINH_QUAN_HE": _merged_pdf(
        "quan_he.pdf", _files(Q1_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, 100)
    ),
    **UPLOAD_CONFIG_SOUTH_GUARDIAN,
    "OTHER_MATERIALS": [
        _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
        _files(Q1_TAI_LIEU_KHAC_OUTPUT_PATH, 5),
    ],
}
# South Q2, same idea: started from the North Q2 table.
UPLOAD_CONFIG_SOUTH_Q2: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    "THU_MOI": _q_letter(Q2_THU_MOI_OUTPUT_PATH, 2),
    # Same layout as South Q1. One PDF of every file in tham-than\cccd.
    "CCCD_NGUOI_MOI": _merged_pdf(
        "cccd_nguoi_moi.pdf", _files(Q2_CCCD_NGUOI_MOI_OUTPUT_PATH, 100)
    ),
    "CCCD_NGUOI_MOI_THU_MOI": _q_letter(Q2_THU_MOI_OUTPUT_PATH, 1),
    # One PDF of every qcm_* file in tham-than\quan-he.
    "CCCD_NGUOI_MOI_QUAN_HE": _merged_pdf(
        "quan_he_qcm.pdf", _files(Q2_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, 100, prefix="qcm_")
    ),
    # Invitation letter category _3: the letter (not the relationship proof).
    "THU_MOI_3": _q_letter(Q2_THU_MOI_OUTPUT_PATH, 1),
    "OTHER_MATERIALS": [
        _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
        _files(Q2_TAI_LIEU_KHAC_OUTPUT_PATH, 5),
    ],
    "UNDER_18": _files(L_15_UNDER_18_DOCUMENTS_OUTPUT_PATH, 5),
}
# South S2, same idea: started from the North S2 table.
UPLOAD_CONFIG_SOUTH_S2: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    # One PDF of every file in tham-than\cccd (smoi_* files).
    "CCCD_NGUOI_MOI": _merged_pdf(
        "cccd_nguoi_moi.pdf", _files(S2_CCCD_NGUOI_MOI_OUTPUT_PATH, 100)
    ),
    # The applicant's own letter first; the generated one when there is none.
    "THU_MOI": _first_nonempty(
        _files(S2_THU_MOI_OUTPUT_PATH, 1, exclude=(S2_GENERATED_THU_MOI_NAME,)),
        _files(S2_THU_MOI_OUTPUT_PATH, 1, names=(S2_GENERATED_THU_MOI_NAME,)),
    ),
    # One PDF of every file in tham-than\quan-he (scm_* files).
    "CHUNG_MINH_QUAN_HE": _merged_pdf(
        "quan_he.pdf", _files(S2_CHUNG_MINH_QUAN_HE_OUTPUT_PATH, 100)
    ),
    "OTHER_MATERIALS": [
        _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
        _files(S2_TAI_LIEU_KHAC_OUTPUT_PATH, 5),
    ],
}
# South F, same idea: started from the North F table.
UPLOAD_CONFIG_SOUTH_F: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    "THU_MOI": _files(F_THU_MOI_OUTPUT_PATH, 2),
    "QUYET_DINH_DU_HOC": _files(F_QUYET_DINH_DU_HOC_OUTPUT_PATH, 2),
    "VISA_CENTER_CONFIRMATION": _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
}
# South X1, same idea: started from the North X1 table.
UPLOAD_CONFIG_SOUTH_X1: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    "GIAY_BAO_NHAP_HOC": _files(X_GIAY_BAO_NHAP_HOC_OUTPUT_PATH, 2),
    "JW": _files(X_JW_OUTPUT_PATH, 3),
    "VISA_CENTER_CONFIRMATION": _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
}
# South X2, same idea: started from the North X2 table.
UPLOAD_CONFIG_SOUTH_X2: dict[str, object] = {
    "PASSPORT_INFO_PAGE": _passport_image(),
    "PREV_CHINESE_VISA": [
        _files(L_15_PREVIOUS_TRAVEL_CHINA_VISA_PHOTOS_OUTPUT_PATH, 3),
        _files(L_15_PREVIOUS_TRAVEL_VISA_PHOTOS_OUTPUT_PATH, 3),
    ],
    "HUKOU_OR_EMPLOYMENT_LETTER": _south_hukou(),
    "GIAY_BAO_NHAP_HOC": _files(X_GIAY_BAO_NHAP_HOC_OUTPUT_PATH, 2),
    "JW": _files(X_JW_OUTPUT_PATH, 1),
    "VISA_CENTER_CONFIRMATION": _files(L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH, 1),
}
if REGION == REGION_SOUTH:
    UPLOAD_CONFIG["L30"] = {**UPLOAD_CONFIG["L30"], **UPLOAD_CONFIG_SOUTH_GUARDIAN}
    UPLOAD_CONFIG["M"] = UPLOAD_CONFIG_SOUTH_M
    UPLOAD_CONFIG["Q1"] = UPLOAD_CONFIG_SOUTH_Q1
    UPLOAD_CONFIG["Q2"] = UPLOAD_CONFIG_SOUTH_Q2
    UPLOAD_CONFIG["S2"] = UPLOAD_CONFIG_SOUTH_S2
    UPLOAD_CONFIG["F"] = UPLOAD_CONFIG_SOUTH_F
    UPLOAD_CONFIG["X1"] = UPLOAD_CONFIG_SOUTH_X1
    UPLOAD_CONFIG["X2"] = UPLOAD_CONFIG_SOUTH_X2
# Chinese residence permit photos, both regions (slots: _CHINA_RESIDENCE_PERMIT_SLOT).
for _visa_config in UPLOAD_CONFIG.values():
    _visa_config["CHINA_RESIDENCE_PERMIT"] = _files(
        CHINA_RESIDENCE_PERMIT_OUTPUT_PATH, 1
    )
    # Old passport and its Chinese visas (see OLD_PASSPORT_CHINA_VISA_OUTPUT_PATH).
    if REGION == REGION_SOUTH:
        _visa_config["OLD_PASSPORT_PAGE"] = _files(
            OLD_PASSPORT_CHINA_VISA_OUTPUT_PATH,
            1,
            prefix=OLD_PASSPORT_PAGE_PREFIX,
            newest_first=True,
        )
        _visa_config["OLD_PASSPORT_CHINA_VISA"] = _files(
            OLD_PASSPORT_CHINA_VISA_OUTPUT_PATH,
            1,
            prefix=OLD_PASSPORT_VISA_PREFIX,
            newest_first=True,
        )
    else:
        _prev = _visa_config["PREV_CHINESE_VISA"]
        _visa_config["PREV_CHINESE_VISA"] = [
            *(_prev if isinstance(_prev, list) else [_prev]),
            _files(
                OLD_PASSPORT_CHINA_VISA_OUTPUT_PATH,
                3,
                prefix=OLD_PASSPORT_VISA_PREFIX,
                newest_first=True,
            ),
        ]


UNIT_OF_HOTEL = 5870276

GIVEN_MALE_VIETNAMESE_NAMES = (
    "Anh Duy",
    "Bao Long",
    "Chi Bao",
    "Cong Minh",
    "Duc Anh",
    "Duc Huy",
    "Duc Manh",
    "Duc Thang",
    "Gia Huy",
    "Hai Dang",
    "Hoang Anh",
    "Hoang Long",
    "Huu Phuc",
    "Huu Thang",
    "Khac Minh",
    "Le Minh",
    "Manh Cuong",
    "Minh Anh",
    "Minh Duc",
    "Minh Hieu",
    "Minh Hoang",
    "Minh Khang",
    "Minh Quan",
    "Ngoc Anh",
    "Ngoc Minh",
    "Phuc An",
    "Phuc Thinh",
    "Quang Huy",
    "Quang Minh",
    "Quang Vinh",
    "Quoc Anh",
    "Quoc Huy",
    "Quoc Khanh",
    "Quoc Thang",
    "Quoc Trung",
    "Tan Phat",
    "Thanh Dat",
    "Thanh Long",
    "Thien An",
    "Thien Phuc",
    "Thien Tu",
    "Tuan Anh",
    "Tuan Kiet",
    "Tuan Minh",
    "Tuan Vu",
    "Van Duc",
    "Viet Anh",
    "Viet Duc",
    "Viet Hoang",
    "Viet Hung",
    "Viet Khang",
    "Viet Long",
    "Viet Phuc",
    "Viet Quan",
    "Viet Thang",
    "Viet Tuan",
)

SEX_MAP = {
    "1": "M",
    "2": "F",
}

NATIONALITY_MAP = {
    "VNM": "Viet Nam",
}

BASE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "vi-VN",
    "Origin": "https://bio.visaforchina.cn",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/148.0.0.0 Safari/537.36"
    ),
}


# Mapping loại hộ chiếu -> mã
PASSPORT_TYPE_CODE = {
    "Ordinary": "707001",
    "Service": "707002",
    "Diplomatic": "707003",
    "Official": "707004",
    "Special": "707005",
    "Other": "707006",
}

# Mapping ký hiệu passport -> loại
PASSPORT_SYMBOL_MAP = {
    "P": "Ordinary",  # Phổ thông
    "S": "Service",  # Công vụ
    "D": "Diplomatic",  # Ngoại giao
    "O": "Official",  # Official / Công vụ
    "SP": "Special",  # Đặc biệt (nếu có)
    "X": "Other",  # Khác / fallback
}

EMERGENCY_RELATION_FATHER = "BO"
EMERGENCY_RELATION_MOTHER = "ME"

# Inviter relation labels (normalized: lowercase, single spaces) used to tick
# the relation checkboxes on the invitation letter (thu moi).
INVITER_RELATION_SPOUSE = frozenset(
    {"spouse", "husband", "wife", "vo chong", "vợ chồng", "vo", "chong"}
)
# Step-parents / step-children have no box of their own on the letter: they tick
# the parents / children boxes (2026-11-25).
INVITER_RELATION_PARENTS = frozenset(
    {"parents", "father", "mother", "bo me", "ba me", "cha me", "bo", "ba", "cha", "me",
     "cha duong", "bo duong", "me ke", "me duong", "di ghe", "stepfather", "stepmother"}
)
INVITER_RELATION_SIBLINGS = frozenset(
    {
        "siblings",
        "brother",
        "sister",
        "anh em",
        "anh chi em",
        "anh",
        "chi",
        "em",
        "anh trai",
        "chi gai",
        "em trai",
        "em gai",
    }
)
INVITER_RELATION_CHILDREN = frozenset(
    {"children", "child", "son", "daughter", "con", "con cai", "con trai", "con gai",
     "con rieng", "con trai rieng", "con gai rieng", "con vo", "con chong",
     "con rieng cua vo", "con rieng cua chong", "stepson", "stepdaughter", "stepchild"}
)
INVITER_RELATION_SPOUSE_PARENTS = frozenset(
    {
        "spouseparents",
        "cha me vo chong",
        "cha me vo",
        "cha me chong",
        "bo me vo",
        "bo me chong",
        "cha vo",
        "cha chong",
        "bo vo",
        "bo chong",
        "ba vo",
        "ba chong",
        "me vo",
        "me chong",
    }
)
INVITER_RELATION_PATERNAL_GRANDPARENTS = frozenset(
    {"paternalgrandparents", "ong ba noi", "ong noi", "ba noi"}
)
INVITER_RELATION_MATERNAL_GRANDPARENTS = frozenset(
    {"maternalgrandparents", "ong ba ngoai", "ong ngoai", "ba ngoai"}
)
INVITER_RELATION_GRANDCHILDREN = frozenset({"grandchildren", "chau noi"})
INVITER_RELATION_MATERNAL_GRANDCHILDREN = frozenset(
    {"maternalgrandchildren", "chau ngoai"}
)
INVITER_RELATION_CHILDREN_SPOUSE = frozenset(
    {"childrenspouse", "con dau con re", "con dau", "con re"}
)
# Ticks 未婚妻（夫） ({{ fiance }}): only this label, e.g. S2 "CHONG SAP CUOI".
INVITER_RELATION_FIANCE = frozenset({"chong sap cuoi"})

# Invitation letter signed on behalf of a minor inviter (Q_Template_guarantor):
# request "guarantorRelation" (lowercase, accents optional) -> who signs.
# Unaccented "ba" means father, as in INVITER_RELATION_PARENTS; grandmother is "bà".
GUARANTOR_RELATION_ZH = {
    **dict.fromkeys(("bo", "bố", "cha", "ba", "father", "父亲"), "父亲"),
    **dict.fromkeys(("me", "mẹ", "má", "mother", "母亲"), "母亲"),
    **dict.fromkeys(
        ("ông", "ông nội", "ong", "ong noi", "grandfather", "祖父"), "祖父"
    ),
    **dict.fromkeys(("bà", "bà nội", "ba noi", "grandmother", "祖母"), "祖母"),
    **dict.fromkeys(("ông ngoại", "ong ngoai", "外祖父"), "外祖父"),
    **dict.fromkeys(("bà ngoại", "ba ngoai", "外祖母"), "外祖母"),
    **dict.fromkeys(("anh", "anh trai", "brother", "哥哥"), "哥哥"),
    **dict.fromkeys(("chị", "chị gái", "chi", "chi gai", "sister", "姐姐"), "姐姐"),
    **dict.fromkeys(
        ("người giám hộ", "giám hộ", "nguoi giam ho", "giam ho", "guardian", "监护人"),
        "监护人",
    ),
}
GUARANTOR_DEFAULT_RELATION_ZH = "父亲"

# South Q1 / Q2: travel info "inviteRelation" in Chinese. Keys are the request
# inviterRelation, lowercase without accents; other values are sent as given.
SOUTH_INVITE_RELATION_ZH = {
    "chong": "丈夫",
    "vo": "妻子",
    **dict.fromkeys(("bo", "cha", "ba"), "父亲"),
    "me": "母亲",
    "con trai": "儿子",
    "con gai": "女儿",
    **dict.fromkeys(("anh", "anh trai"), "哥哥"),
    **dict.fromkeys(("chi", "chi gai"), "姐姐"),
    "em trai": "弟弟",
    "em gai": "妹妹",
}
GUARANTOR_NOTE_TEMPLATE = "因为孩子还小，所以{relation}替签名"

# South only: inviter relation written on the COVA form (Q1 / Q2 / S2), Vietnamese
# -> Chinese. Keys are normalized: lowercase, no accents ("đ" -> "d"), single
# spaces, e.g. "CHONG" / "Chồng" -> "chong" -> 丈夫. Labels that become ambiguous
# once accents are gone are left out: "ba" (bố / bà), "ong", "em", "chau".
# Unknown labels are sent as given.
INVITER_RELATION_ZH_SOUTH = {
    # Spouse
    **dict.fromkeys(("vo chong", "spouse"), "配偶"),
    **dict.fromkeys(("phu the",), "夫妻"),
    **dict.fromkeys(("chong", "ck", "ong xa", "husband"), "丈夫"),
    **dict.fromkeys(("vo", "vk", "ba xa", "wife"), "妻子"),
    # Parents
    **dict.fromkeys(("cha", "bo", "cha ruot", "bo ruot", "father"), "父亲"),
    **dict.fromkeys(("me", "ma", "me ruot", "mother"), "母亲"),
    **dict.fromkeys(("cha me", "bo me", "parents"), "父母"),
    **dict.fromkeys(("cha duong", "bo duong", "stepfather"), "继父"),
    **dict.fromkeys(("me ke", "me duong", "di ghe", "stepmother"), "继母"),
    # Children
    **dict.fromkeys(("con", "con cai", "children", "child"), "子女"),
    **dict.fromkeys(("con trai", "son"), "儿子"),
    **dict.fromkeys(("con gai", "daughter"), "女儿"),
    **dict.fromkeys(
        (
            "con rieng",
            "con vo",
            "con chong",
            "con rieng cua vo",
            "con rieng cua chong",
            "con rieng (con vo)",
            "con rieng (con chong)",
            "con trai rieng",
            "stepson",
            "stepchild",
        ),
        "继子",
    ),
    **dict.fromkeys(("con gai rieng", "stepdaughter"), "继女"),
    **dict.fromkeys(("con re", "son-in-law"), "女婿"),
    **dict.fromkeys(("con dau", "daughter-in-law"), "儿媳"),
    # Spouse's parents
    **dict.fromkeys(("cha vo", "bo vo"), "岳父"),
    **dict.fromkeys(("me vo",), "岳母"),
    **dict.fromkeys(("cha chong", "bo chong"), "公公"),
    **dict.fromkeys(("me chong",), "婆婆"),
    # Siblings and their spouses
    **dict.fromkeys(("anh chi em", "anh em", "chi em", "siblings"), "兄弟姐妹"),
    **dict.fromkeys(("anh", "anh trai", "anh ruot", "brother"), "哥哥"),
    **dict.fromkeys(("chi", "chi gai", "chi ruot", "sister"), "姐姐"),
    **dict.fromkeys(("em trai", "em trai ruot"), "弟弟"),
    **dict.fromkeys(("em gai", "em gai ruot"), "妹妹"),
    **dict.fromkeys(("anh re",), "姐夫"),
    **dict.fromkeys(("em re",), "妹夫"),
    **dict.fromkeys(("chi dau",), "嫂子"),
    **dict.fromkeys(("em dau",), "弟媳"),
    # Grandparents / grandchildren
    **dict.fromkeys(("ong ba noi",), "祖父母"),
    **dict.fromkeys(("ong noi",), "祖父"),
    **dict.fromkeys(("ba noi",), "祖母"),
    **dict.fromkeys(("ong ba ngoai",), "外祖父母"),
    **dict.fromkeys(("ong ngoai",), "外祖父"),
    **dict.fromkeys(("ba ngoai",), "外祖母"),
    **dict.fromkeys(("chau noi",), "孙子女"),
    **dict.fromkeys(("chau ngoai",), "外孙子女"),
    # Uncles / aunts
    **dict.fromkeys(("chu",), "叔叔"),
    **dict.fromkeys(("bac",), "伯伯"),
    **dict.fromkeys(("co",), "姑姑"),
    **dict.fromkeys(("cau",), "舅舅"),
    **dict.fromkeys(("di",), "阿姨"),
    # S2: ex-spouse, fiancé(e), marriage registration
    **dict.fromkeys(("chong cu", "ex-husband"), "前夫"),
    **dict.fromkeys(("vo cu", "ex-wife"), "前妻"),
    **dict.fromkeys(("vi hon phu", "chong sap cuoi", "hon phu", "fiance"), "未婚夫"),
    **dict.fromkeys(("vi hon the", "vo sap cuoi", "hon the", "fiancee"), "未婚妻"),
    **dict.fromkeys(("dang ky ket hon",), "登记结婚"),
}

# Vietnam retirement age (Labour Code 2019, Decree 135/2020), in months, by
# passport sex code ("1" male, "2" female): starts at the 2021 age and rises by
# a fixed step each year until the final age. Applicants at or above it are
# declared retired on the work info step.
RETIREMENT_AGE_BASE_YEAR = 2021
RETIREMENT_AGE_MALE_MONTHS = (60 * 12 + 3, 3, 62 * 12)  # (2021 age, step/year, max)
RETIREMENT_AGE_FEMALE_MONTHS = (55 * 12 + 4, 4, 60 * 12)
RETIRED_JOB_TYPE = "713001"
RETIRED_NOT_APPLY_REMARK = "NGHI HUU"
