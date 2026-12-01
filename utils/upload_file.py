from pathlib import Path
from flows.flow_payloads import (
    build_upload_material_body,
)
from api import (
    api_upload_file,
)
from utils.download_r2 import download_r2_folder

DATA_RESOURCE_DIR = Path(__file__).resolve().parent / ".." / "resources"
DATA_R2_PREFIX = "data/"
_DOWNLOADED_PREFIXES: set[str] = set()
_DOWNLOADED_BUSINESS_FOLDERS: set[str] = set()
_DOWNLOADED_SCHOOL_FOLDERS: set[str] = set()
_CURRENT_DATA_FOLDER: Path | None = None


def _sanitize_folder_suffix(value: str) -> str:
    text = str(value or "").strip().strip('"').strip("'")
    text = "".join(ch for ch in text if ch.isalnum() or ch in {"_", "-"})
    return text or "default"


def _passport_data_dir(prefix: str) -> Path:
    return DATA_RESOURCE_DIR / f"data_{_sanitize_folder_suffix(prefix)}"


def ensure_data_folder_downloaded(
    prefix: str = DATA_R2_PREFIX,
    extra_prefixes: list[str] | tuple[str, ...] | None = None,
) -> None:
    global _CURRENT_DATA_FOLDER
    prefixes = [prefix, *(extra_prefixes or [])]
    for item in prefixes:
        normalized = str(item or "").strip()
        if not normalized:
            continue
        target_dir = _passport_data_dir(normalized)
        if normalized in _DOWNLOADED_PREFIXES and target_dir.exists():
            _CURRENT_DATA_FOLDER = target_dir
            continue
        download_r2_folder(prefix=normalized, local_dir=str(target_dir))
        _DOWNLOADED_PREFIXES.add(normalized)
        _CURRENT_DATA_FOLDER = target_dir


def cleanup_data_folder() -> None:
    global _DOWNLOADED_PREFIXES, _DOWNLOADED_BUSINESS_FOLDERS
    global _DOWNLOADED_SCHOOL_FOLDERS
    global _CURRENT_DATA_FOLDER
    # Keep local `data_<passport>` folders for debugging / reuse.
    for path in sorted(DATA_RESOURCE_DIR.glob("data_*"), reverse=True):
        if path.is_dir():
            for item in sorted(path.rglob("*"), reverse=True):
                if item.is_file() or item.is_symlink():
                    item.unlink(missing_ok=True)
                elif item.is_dir():
                    item.rmdir()
            path.rmdir()

    business_dir = DATA_RESOURCE_DIR / "doanh-nghiep"
    if business_dir.exists() and business_dir.is_dir():
        for item in sorted(business_dir.rglob("*"), reverse=True):
            if item.is_file() or item.is_symlink():
                item.unlink(missing_ok=True)
            elif item.is_dir():
                item.rmdir()
        business_dir.rmdir()

    school_dir = DATA_RESOURCE_DIR / "du-hoc"
    if school_dir.exists() and school_dir.is_dir():
        for item in sorted(school_dir.rglob("*"), reverse=True):
            if item.is_file() or item.is_symlink():
                item.unlink(missing_ok=True)
            elif item.is_dir():
                item.rmdir()
        school_dir.rmdir()

    _DOWNLOADED_PREFIXES = set()
    _DOWNLOADED_BUSINESS_FOLDERS = set()
    _DOWNLOADED_SCHOOL_FOLDERS = set()
    _CURRENT_DATA_FOLDER = None


def get_files(folder_path, x, prefix: str = "", exclude=(), names=()):
    relative_folder = folder_path.lstrip("/\\")
    search_bases = []
    if _CURRENT_DATA_FOLDER:
        search_bases.append(_CURRENT_DATA_FOLDER)
    search_bases.append(DATA_RESOURCE_DIR)

    folder = None
    for folder_base in search_bases:
        candidate = folder_base / relative_folder
        if candidate.exists() and candidate.is_dir():
            folder = candidate
            break

    if folder is None:
        return []

    files = [f for f in folder.iterdir() if f.is_file()]
    if prefix:
        files = [f for f in files if f.name.lower().startswith(prefix.lower())]
    if exclude:
        skipped = {name.lower() for name in exclude}
        files = [f for f in files if f.stem.lower() not in skipped]
    if names:
        by_stem: dict[str, Path] = {}
        for f in sorted(files, key=lambda f: f.name.lower()):
            by_stem.setdefault(f.stem.lower(), f)
        files = [by_stem[n.lower()] for n in names if n.lower() in by_stem]
    return files[:x]


MERGED_PDF_FOLDER = "_merged"


# Merged PDF size budget: COVA answers 500 INTERNAL_ERROR to a merged PDF of
# ~12 MB (7 phone photos). Images are shrunk before merging, harder level by
# level, until the PDF fits (or the last level is reached).
MERGED_PDF_MAX_BYTES = 4 * 1024 * 1024
# (longest side in px, JPEG quality)
MERGE_IMAGE_LEVELS = ((2000, 80), (1600, 72), (1280, 65), (1024, 55))


def _shrunk_jpeg(path: Path, max_side: int, quality: int) -> bytes:
    """The image as JPEG bytes: EXIF rotation applied, longest side <= max_side."""
    from io import BytesIO

    from PIL import Image, ImageOps

    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.thumbnail((max_side, max_side), Image.LANCZOS)
        out = BytesIO()
        img.save(out, format="JPEG", quality=quality, optimize=True)
        return out.getvalue()


# Every page of a merged PDF gets this width (A4 width, in points); the height
# follows the page's own ratio. Pages taken 1:1 from images of different sizes
# came out with different widths (passport photo vs. a small stamp page).
MERGED_PAGE_WIDTH = 595.0


def _add_same_width(merged, src) -> None:
    """Append every page of ``src`` to ``merged``, scaled to MERGED_PAGE_WIDTH."""
    import fitz

    for pno in range(src.page_count):
        r = src[pno].rect
        if r.width <= 0 or r.height <= 0:
            continue
        height = MERGED_PAGE_WIDTH * r.height / r.width
        page = merged.new_page(width=MERGED_PAGE_WIDTH, height=height)
        page.show_pdf_page(fitz.Rect(0, 0, MERGED_PAGE_WIDTH, height), src, pno)


def _merge_pdf_bytes(files: list[Path], max_side: int, quality: int) -> tuple[bytes, int]:
    """(pdf bytes, page count) of ``files`` merged; images shrunk to the level,
    every page the same width."""
    import fitz

    merged = fitz.open()
    try:
        for path in files:
            try:
                with fitz.open(str(path)) as src:
                    if src.is_pdf:
                        _add_same_width(merged, src)
                        continue
                jpeg = _shrunk_jpeg(path, max_side, quality)
                with fitz.open(stream=jpeg, filetype="jpg") as img_doc:
                    with fitz.open("pdf", img_doc.convert_to_pdf()) as page_pdf:
                        _add_same_width(merged, page_pdf)
            except Exception as exc:  # unreadable file: skip it, keep the rest
                print(f"[merge_pdf] skip {path.name}: {exc}", flush=True)
        if merged.page_count == 0:
            return b"", 0
        return merged.tobytes(garbage=3, deflate=True), merged.page_count
    finally:
        merged.close()


def merge_files_to_pdf(files: list[Path], name: str) -> Path | None:
    """Merge ``files`` (PDFs or images), sorted by name, into one PDF saved as
    data_<passport>/_merged/<name>. Images are shrunk first so the PDF stays
    under MERGED_PDF_MAX_BYTES (PDF pages are kept as they are).
    None when no page could be added."""
    out_dir = (_CURRENT_DATA_FOLDER or DATA_RESOURCE_DIR) / MERGED_PDF_FOLDER
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / name
    ordered = sorted(files, key=lambda f: f.name.lower())
    data, pages = b"", 0
    for max_side, quality in MERGE_IMAGE_LEVELS:
        data, pages = _merge_pdf_bytes(ordered, max_side, quality)
        if not pages or len(data) <= MERGED_PDF_MAX_BYTES:
            break
    if not pages:
        return None
    if len(data) > MERGED_PDF_MAX_BYTES:
        print(f"[merge_pdf] {name}: {len(data) / 1048576:.1f} MB, still over "
              f"{MERGED_PDF_MAX_BYTES / 1048576:.0f} MB after shrinking", flush=True)
    print(f"[merge_pdf] {name}: {pages} pages, {len(data) / 1048576:.2f} MB "
          f"(images <= {max_side}px, q{quality})", flush=True)
    out.unlink(missing_ok=True)
    out.write_bytes(data)
    return out


async def api_upload_file_common(
    client: str,
    token: str,
    tmp_secret: str,
    file_name: str,
    category_code: str,
    material_code: str,
    first_applyid: str,
) -> tuple[bool, dict]:
    body = build_upload_material_body(
        file_name,
        category_code,
        material_code,
        first_applyid,
    )
    return await api_upload_file(client, token, tmp_secret, body)


def get_passport_file_path(passport_folder: str, prefix: str) -> str | None:
    ensure_data_folder_downloaded(prefix)

    folder_name = str(passport_folder or "").strip().lstrip("/\\")
    folder = (
        _CURRENT_DATA_FOLDER
        if not folder_name or folder_name.lower() == "resrouces/data"
        else (_CURRENT_DATA_FOLDER or DATA_RESOURCE_DIR) / folder_name
    )
    if not folder.exists() or not folder.is_dir():
        return None

    image_extensions = {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".bmp",
        ".gif",
        ".tif",
        ".tiff",
    }
    search_roots = []
    passport_dir = folder / "passport"
    if passport_dir.exists() and passport_dir.is_dir():
        search_roots.append(passport_dir)
    search_roots.append(folder)

    def _find_first_image(paths):
        for root in paths:
            for p in root.rglob("*"):
                if p.is_file() and p.suffix.lower() in image_extensions:
                    return p
        return None

    first_file = _find_first_image(search_roots)
    if first_file is None:
        first_file = next(
            (
                p
                for p in folder.rglob("*")
                if p.is_file() and p.suffix.lower() in image_extensions
            ),
            None,
        )

    file_path = str(first_file) if first_file else None
    return file_path


def ensure_company_doanh_nghiep_downloaded(company_passport: str) -> None:
    normalized = str(company_passport or "").strip().strip('"').strip("'")
    if not normalized:
        print("[company_download] skip: empty company_passport")
        return

    target_key = normalized
    if target_key in _DOWNLOADED_BUSINESS_FOLDERS:
        print(f"[company_download] skip: already downloaded {normalized}")
        return

    print(
        f"[company_download] downloading prefix={normalized}/doanh-nghiep "
        f"to local_dir={DATA_RESOURCE_DIR / 'doanh-nghiep'}"
    )
    download_r2_folder(
        prefix=f"{normalized}/doanh-nghiep",
        local_dir=str(DATA_RESOURCE_DIR / "doanh-nghiep"),
    )
    _DOWNLOADED_BUSINESS_FOLDERS.add(target_key)
    print(f"[company_download] done: {normalized}")


def ensure_school_downloaded(school_passport: str) -> None:
    normalized = str(school_passport or "").strip().strip('"').strip("'")
    if not normalized:
        print("[school_download] skip: empty school_passport")
        return

    target_key = normalized
    if target_key in _DOWNLOADED_SCHOOL_FOLDERS:
        print(f"[school_download] skip: already downloaded {normalized}")
        return

    print(
        f"[school_download] downloading prefix={normalized}/du-hoc "
        f"to local_dir={DATA_RESOURCE_DIR / 'du-hoc'}"
    )
    download_r2_folder(
        prefix=f"{normalized}/du-hoc",
        local_dir=str(DATA_RESOURCE_DIR / "du-hoc"),
    )
    _DOWNLOADED_SCHOOL_FOLDERS.add(target_key)
    print(f"[school_download] done: {normalized}")
