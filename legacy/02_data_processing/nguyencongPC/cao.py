"""
NguyenCongPC Macro-Grouping Scraper
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Cào thông số kỹ thuật từ nguyencongpc.vn và gom vào 3 cột macro:

  Core_Specs    │ CPU · RAM · SSD · GPU · Board · PSU · Tản nhiệt
  Display_Specs │ Màn hình · Hz · Panel · Resolution · Gamut…
  Misc_Specs    │ OS · Pin · Trọng lượng · Cổng · WiFi · Bảo hành…

Giá trị giữ nguyên text gốc, KHÔNG cắt xén regex.
Các entry trong mỗi cột nối bằng " | ".

Cách chạy:
  # Test 5 sản phẩm từ file URL
  python cao.py --mode test --input urls.txt

  # Test từ CSV có cột 'url'
  python cao.py --mode test --input master_clean.csv

  # Full toàn bộ URL trong file
  python cao.py --mode full --input urls.txt

  # Không có --input → tự khám phá từ trang danh mục
  python cao.py --mode test
"""

from __future__ import annotations

import re, json, ast, time, random, sys, logging
from datetime import datetime
from pathlib import Path
from typing import Iterator
import argparse

# ── Kiểm tra thư viện bắt buộc ──────────────────────────
_MISSING = []
try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    _MISSING.append("requests")
try:
    from bs4 import BeautifulSoup
except ImportError:
    _MISSING.append("beautifulsoup4")
try:
    import pandas as pd
except ImportError:
    _MISSING.append("pandas")

if _MISSING:
    print(f"Thiếu thư viện: pip install {' '.join(_MISSING)}")
    sys.exit(1)


# ══════════════════════════════════════════════════════════
# LOGGING
# ══════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("nguyencongpc")


# ══════════════════════════════════════════════════════════
# CẤU HÌNH CHUNG
# ══════════════════════════════════════════════════════════
BASE_URL   = "https://nguyencongpc.vn"
SEP        = " | "          # dấu phân cách entry trong cột macro
SLEEP_MIN  = 1.2            # giây – delay tối thiểu giữa 2 request
SLEEP_MAX  = 2.8            # giây – delay tối đa
TIMEOUT    = 15             # giây – timeout mỗi request
MAX_RETRY  = 3              # số lần thử lại khi lỗi mạng

# Danh mục mặc định khi không có --input
DEFAULT_CATEGORIES = [
    "/laptop",
    "/pc-bo",
    "/man-hinh",
    "/linh-kien-may-tinh/card-man-hinh",
    "/linh-kien-may-tinh/o-cung-ssd",
    "/linh-kien-may-tinh/ram",
]

HEADERS = {
    "User-Agent":
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


# ══════════════════════════════════════════════════════════
# TẦNG 1 – MACRO SCHEMA (word-token matching)
#
# Mỗi phần tử: ([alias, ...], group)
# group ∈ {"CORE", "DISPLAY", "MISC"}
# Đặt rule cụ thể TRƯỚC rule tổng quát để tránh false-positive.
# ══════════════════════════════════════════════════════════
MACRO_SCHEMA: list[tuple[list[str], str]] = [

    # ── CORE ── CPU ──────────────────────────────────────
    (["CPU", "Bộ vi xử lý", "Bộ VXL", "Vi xử lý",
      "Processor", "Bộ vi xử lí", "Bộ xử lý CPU",
      "Tên sản phẩm CPU"], "CORE"),

    # ── CORE ── RAM timing (đặt trước "Bộ nhớ" chung) ───
    (["Tốc độ bộ nhớ", "Bus RAM", "Xung nhịp RAM",
      "Độ trễ CAS", "CAS Latency", "Timing RAM",
      "Điện áp RAM", "Điện áp"], "CORE"),

    # ── CORE ── RAM ──────────────────────────────────────
    (["RAM", "Dung lượng RAM", "Loại RAM", "Chuẩn RAM",
      "Bộ nhớ trong", "Bộ nhớ RAM", "Bộ nhớ hệ thống",
      "Memory", "Bộ nhớ"], "CORE"),

    # ── CORE ── Storage ──────────────────────────────────
    (["Ổ cứng SSD", "Ổ cứng HDD", "Dung lượng lưu trữ",
      "Loại ổ cứng", "Chuẩn SSD", "Ổ cứng",
      "SSD", "HDD", "Storage", "Lưu trữ"], "CORE"),

    # ── CORE ── GPU ──────────────────────────────────────
    (["Card đồ họa", "Card màn hình", "Card đồ hoạ",
      "Cạc đồ họa", "Nhân đồ họa", "Chip đồ họa",
      "VRAM", "Bộ nhớ card đồ họa", "Bộ nhớ card",
      "VGA", "GPU", "Đồ họa"], "CORE"),

    # ── CORE ── Mainboard / Chipset ──────────────────────
    (["Bo mạch chủ", "Mainboard", "Chipset",
      "CHIPSET", "Bo mạch"], "CORE"),

    # ── CORE ── PSU ──────────────────────────────────────
    (["Công suất nguồn", "Nguồn máy tính",
      "PSU", "Nguồn", "Công suất"], "CORE"),

    # ── CORE ── Tản nhiệt ────────────────────────────────
    (["Tản nhiệt", "Cooling", "Hệ thống làm mát",
      "Quạt tản nhiệt"], "CORE"),

    # ── DISPLAY ── Kích thước / tổng hợp ─────────────────
    (["Kích thước màn hình", "Kích cỡ màn hình",
      "Size màn hình", "Màn hình"], "DISPLAY"),

    # ── DISPLAY ── Độ phân giải ───────────────────────────
    (["Độ phân giải", "Resolution",
      "Độ phân giải màn hình"], "DISPLAY"),

    # ── DISPLAY ── Tần số quét ────────────────────────────
    (["Tần số quét", "Refresh Rate",
      "Tần số làm mới", "Tốc độ làm mới"], "DISPLAY"),

    # ── DISPLAY ── Tấm nền ───────────────────────────────
    (["Tấm nền", "Panel", "Loại tấm nền",
      "Loại Panel", "Công nghệ màn hình"], "DISPLAY"),

    # ── DISPLAY ── Màu / Độ sáng ─────────────────────────
    (["Độ sáng", "Brightness", "Nits",
      "Độ phủ màu", "Gamut", "NTSC", "sRGB", "DCI-P3",
      "HDR"], "DISPLAY"),

    # ── DISPLAY ── Response time ──────────────────────────
    (["Thời gian phản hồi", "Response Time"], "DISPLAY"),

    # ── DISPLAY ── Tỉ lệ / viền ──────────────────────────
    (["Tỉ lệ khung hình", "Aspect Ratio",
      "Tỉ lệ viền", "Bezel"], "DISPLAY"),

    # ── DISPLAY ── Cổng video màn hình rời ───────────────
    (["HDMI", "DisplayPort", "DVI",
      "Thunderbolt", "VGA Port"], "DISPLAY"),

    # ── MISC ── OS ───────────────────────────────────────
    (["Hệ điều hành", "OS", "HĐH",
      "Hệ điều hành đi kèm"], "MISC"),

    # ── MISC ── Pin ──────────────────────────────────────
    (["Pin", "Battery", "Dung lượng pin",
      "Số cell pin", "Thời lượng pin"], "MISC"),

    # ── MISC ── Trọng lượng ──────────────────────────────
    (["Trọng lượng", "Khối lượng",
      "Weight", "Trọng Lượng"], "MISC"),

    # ── MISC ── Kích thước máy ───────────────────────────
    (["Kích thước sản phẩm", "Kích thước (Dài x Rộng x Cao)",
      "Dimensions", "Kích thước", "Kích Thước"], "MISC"),

    # ── MISC ── Kết nối ──────────────────────────────────
    (["Cổng kết nối", "Cổng giao tiếp",
      "Cổng I/O", "I/O Port", "Kết nối"], "MISC"),

    # ── MISC ── Không dây ────────────────────────────────
    (["Wifi", "WiFi", "Chuẩn WIFI", "Chuẩn Wi-Fi",
      "Wireless", "Kết nối không dây"], "MISC"),

    # ── MISC ── Bluetooth ────────────────────────────────
    (["Bluetooth"], "MISC"),

    # ── MISC ── Bàn phím ─────────────────────────────────
    (["Bàn phím", "Keyboard",
      "Led-Keyboard", "Đèn bàn phím"], "MISC"),

    # ── MISC ── Webcam ───────────────────────────────────
    (["Webcam", "Camera", "WebCam"], "MISC"),

    # ── MISC ── Âm thanh ─────────────────────────────────
    (["Âm thanh", "Loa", "Audio",
      "Sound", "Speaker"], "MISC"),

    # ── MISC ── Màu sắc sản phẩm ─────────────────────────
    (["Màu sắc", "Màu", "Color", "Colour"], "MISC"),

    # ── MISC ── Bảo hành ─────────────────────────────────
    (["Bảo hành", "Bảo hàng", "Warranty"], "MISC"),

    # ── MISC ── Xuất xứ ──────────────────────────────────
    (["Xuất xứ", "Origin", "Thương hiệu",
      "Brand", "Nhà sản xuất", "Manufacturer"], "MISC"),
]

# Pre-compile token sets
def _tokens(text: str) -> frozenset[str]:
    return frozenset(re.sub(r"\s+", " ", text.strip().lower()).split())

_COMPILED: list[tuple[list[frozenset[str]], str]] = [
    ([_tokens(a) for a in aliases], grp)
    for aliases, grp in MACRO_SCHEMA
]


def classify_key(key: str) -> str:
    """
    Phân loại JSON key vào "CORE" | "DISPLAY" | "MISC".

    CHỈ dùng chiều alias_tokens ⊆ key_tokens:
      → alias phải là SUBSET của key (alias ngắn hơn hoặc bằng key).
      → Ngăn false-positive như:
           key="Màn hình" khớp alias="Card màn hình"  (key ⊄ alias ✓)
           key="Kích thước" khớp alias="Kích thước màn hình" (key ⊄ alias ✓)

    Ưu tiên alias ngắn nhất khớp được (most-specific alias trong schema
    đã được đặt đầu list, nên rule đầu tiên khớp thắng).
    Mặc định → "MISC".
    """
    key_tk = _tokens(key)
    for alias_sets, grp in _COMPILED:
        for a_tk in alias_sets:
            # Chỉ một chiều: alias phải là subset (hoặc bằng) key
            if a_tk and a_tk.issubset(key_tk):
                return grp
    return "MISC"


def build_macro_cols(spec_dict: dict) -> dict[str, str]:
    """spec_dict → {"Core_Specs": "…", "Display_Specs": "…", "Misc_Specs": "…"}"""
    buckets: dict[str, list[str]] = {"CORE": [], "DISPLAY": [], "MISC": []}
    for k, v in spec_dict.items():
        buckets[classify_key(k)].append(f"{k}: {str(v).strip()}")
    return {
        "Core_Specs":    SEP.join(buckets["CORE"])    or "",
        "Display_Specs": SEP.join(buckets["DISPLAY"]) or "",
        "Misc_Specs":    SEP.join(buckets["MISC"])    or "",
    }


# ══════════════════════════════════════════════════════════
# TẦNG 2 – HTTP SESSION
# ══════════════════════════════════════════════════════════
def make_session() -> requests.Session:
    """Session với retry tự động + header giả trình duyệt."""
    s = requests.Session()
    retry = Retry(
        total=MAX_RETRY,
        backoff_factor=1.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://",  HTTPAdapter(max_retries=retry))
    s.headers.update(HEADERS)
    return s


def polite_get(session: requests.Session, url: str) -> requests.Response | None:
    """GET với rate-limit lịch sự và log lỗi không crash."""
    time.sleep(random.uniform(SLEEP_MIN, SLEEP_MAX))
    try:
        resp = session.get(url, timeout=TIMEOUT)
        resp.raise_for_status()
        return resp
    except requests.RequestException as exc:
        log.warning(f"GET thất bại [{url}]: {exc}")
        return None


# ══════════════════════════════════════════════════════════
# TẦNG 3 – HTML PARSERS
# Chiến lược đa tầng: thử từng cách, lấy kết quả đầu tiên có data.
# ══════════════════════════════════════════════════════════

def _parse_spec_table(soup: BeautifulSoup) -> dict:
    """
    Chiến lược 1: Tìm bảng <table> chứa cặp (key, value) trong <tr>.
    Chọn table có nhiều row nhất (heuristic: đó là bảng spec).
    """
    spec: dict = {}
    best_table = None
    best_count = 0
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) > best_count:
            best_count = len(rows)
            best_table = table
    if not best_table:
        return spec
    for tr in best_table.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if len(cells) >= 2:
            k = cells[0].get_text(separator=" ", strip=True)
            v = cells[1].get_text(separator=" ", strip=True)
            if k and v:
                spec[k] = v
    return spec


def _parse_spec_dl(soup: BeautifulSoup) -> dict:
    """
    Chiến lược 2: Tìm <dl><dt>key</dt><dd>value</dd></dl>.
    """
    spec: dict = {}
    for dl in soup.find_all("dl"):
        dts = dl.find_all("dt")
        dds = dl.find_all("dd")
        for dt, dd in zip(dts, dds):
            k = dt.get_text(strip=True)
            v = dd.get_text(separator=" ", strip=True)
            if k and v:
                spec[k] = v
    return spec


def _parse_spec_li_pairs(soup: BeautifulSoup) -> dict:
    """
    Chiến lược 3: <li> chứa 2 span/div con (name + value).
    Heuristic: li có đúng 2 con có text.
    """
    spec: dict = {}
    for li in soup.find_all("li"):
        children = [c for c in li.children
                    if hasattr(c, "get_text") and c.get_text(strip=True)]
        if len(children) == 2:
            k = children[0].get_text(strip=True)
            v = children[1].get_text(separator=" ", strip=True)
            # Bỏ qua li trông như menu (key quá ngắn hoặc quá dài)
            if 2 <= len(k) <= 80 and v:
                spec[k] = v
    return spec


def _parse_spec_json_script(soup: BeautifulSoup) -> dict:
    """
    Chiến lược 4: JSON nhúng trong <script> tag.
    Tìm JSON object chứa key liên quan đến specs.
    """
    spec: dict = {}
    SPEC_HINTS = ("specifications", "attributes", "specs", "properties")
    for script in soup.find_all("script"):
        text = script.string or ""
        for hint in SPEC_HINTS:
            if hint.lower() not in text.lower():
                continue
            # Tìm JSON object gần nhất quanh hint
            for match in re.finditer(r"\{[^{}]{20,}\}", text, re.DOTALL):
                try:
                    obj = json.loads(match.group())
                    if isinstance(obj, dict) and len(obj) >= 2:
                        spec.update(obj)
                        return spec
                except (json.JSONDecodeError, ValueError):
                    continue
    return spec


def _parse_spec_data_attr(soup: BeautifulSoup) -> dict:
    """
    Chiến lược 5: JSON trong data-attribute (data-specs, data-product…).
    """
    spec: dict = {}
    for tag in soup.find_all(attrs={"data-specs": True}):
        try:
            obj = json.loads(tag["data-specs"])
            if isinstance(obj, dict):
                spec.update(obj)
                return spec
        except Exception:
            pass
    return spec


# Danh sách CSS selector NguyenCongPC thường dùng cho vùng spec
_SPEC_CONTAINER_SELECTORS = [
    # Selector cụ thể (sẽ được kiểm tra trước)
    ".product-specifications",
    ".specifications",
    ".spec-content",
    ".product-detail-spec",
    ".product-info-spec",
    "#product-specs",
    "#specifications",
    ".tab-specifications",
    # Selector chung hơn (fallback)
    "[class*='spec']",
    "[class*='Spec']",
    "[id*='spec']",
]


def extract_specs_from_page(html: str) -> dict:
    """
    Bóc spec_dict từ HTML trang sản phẩm.
    Thử từng chiến lược theo thứ tự, dừng khi có >= 3 key.
    """
    soup = BeautifulSoup(html, "lxml")

    # Thu hẹp vùng tìm kiếm vào container spec nếu có
    container = None
    for sel in _SPEC_CONTAINER_SELECTORS:
        found = soup.select_one(sel)
        if found:
            container = found
            break
    scope = container if container else soup

    strategies = [
        _parse_spec_json_script,    # JSON trong script (độ tin cậy cao nhất)
        _parse_spec_data_attr,      # JSON trong data-attr
        _parse_spec_table,          # Bảng HTML
        _parse_spec_dl,             # Definition list
        _parse_spec_li_pairs,       # List item pairs
    ]

    for fn in strategies:
        try:
            # JSON script phải tìm trên toàn soup
            result = fn(soup if fn in (_parse_spec_json_script, _parse_spec_data_attr)
                        else scope)
            if len(result) >= 3:
                log.debug(f"  Strategy [{fn.__name__}]: {len(result)} keys")
                return result
        except Exception as exc:
            log.debug(f"  Strategy [{fn.__name__}] lỗi: {exc}")

    return {}


def extract_product_meta(soup: BeautifulSoup, url: str) -> dict:
    """Bóc metadata cơ bản: tên, giá, mã sản phẩm, danh mục."""
    meta: dict = {"url": url}

    # Tên sản phẩm
    for sel in ["h1", "[class*='product-name']", "[class*='title']"]:
        tag = soup.select_one(sel)
        if tag and tag.get_text(strip=True):
            meta["product_name"] = tag.get_text(strip=True)
            break
    meta.setdefault("product_name", "")

    # Giá
    for sel in ["[class*='price']", "[class*='Price']",
                "[itemprop='price']", ".gia-ban"]:
        tag = soup.select_one(sel)
        if tag:
            price_txt = tag.get_text(strip=True)
            price_digits = re.sub(r"[^\d]", "", price_txt)
            if price_digits:
                meta["current_price"] = price_digits
                break
    meta.setdefault("current_price", "")

    # Mã sản phẩm
    for sel in ["[class*='product-code']", "[class*='sku']",
                "[itemprop='sku']", "[class*='ma-sp']"]:
        tag = soup.select_one(sel)
        if tag and tag.get_text(strip=True):
            meta["product_code"] = tag.get_text(strip=True)
            break
    meta.setdefault("product_code", "")

    # Suy đoán danh mục từ breadcrumb hoặc URL
    breadcrumb = soup.select(".breadcrumb a, [class*='breadcrumb'] a")
    if breadcrumb:
        meta["category"] = breadcrumb[-1].get_text(strip=True)
    else:
        # Suy từ segment đầu của path
        parts = [p for p in url.replace(BASE_URL, "").split("/") if p]
        meta["category"] = parts[0].replace("-", " ").title() if parts else ""

    meta["source_shop"] = "NguyenCongPC"
    meta["updated_at"]  = datetime.now().strftime("%Y-%m-%d")
    return meta


# ══════════════════════════════════════════════════════════
# TẦNG 4 – URL DISCOVERY
# ══════════════════════════════════════════════════════════

def discover_product_urls_from_category(
    session: requests.Session, category_path: str
) -> list[str]:
    """
    Lấy URL sản phẩm từ một trang danh mục.
    Heuristic: tìm <a href> trỏ vào domain chính, không phải menu/pagination.
    """
    urls: list[str] = []
    page = 1

    while True:
        sep_char = "?" if "?" not in category_path else "&"
        full_url = f"{BASE_URL}{category_path}{sep_char}page={page}"
        log.info(f"  Khám phá: {full_url}")

        resp = polite_get(session, full_url)
        if not resp:
            break

        soup = BeautifulSoup(resp.text, "lxml")

        # Tìm link sản phẩm (có thể nằm trong grid/list)
        product_links: list[str] = []
        for sel in [
            ".product-item a", ".product-card a",
            "[class*='product'] a", ".item-product a",
            "article a", ".item a[href*='/']",
        ]:
            for a in soup.select(sel):
                href = a.get("href", "")
                if not href:
                    continue
                if href.startswith("/"):
                    href = BASE_URL + href
                if BASE_URL in href and href not in urls:
                    # Loại trừ link menu/category
                    if href.count("/") >= 4:
                        product_links.append(href)

        if not product_links:
            break

        urls.extend(product_links)
        log.info(f"    Trang {page}: +{len(product_links)} URL (tổng: {len(urls)})")

        # Kiểm tra có trang tiếp theo không
        next_btn = soup.select_one(
            "a[rel='next'], .pagination .next, [class*='next-page']"
        )
        if not next_btn:
            break
        page += 1

    return list(dict.fromkeys(urls))  # dedup giữ thứ tự


def load_urls_from_input(input_path: str) -> list[str]:
    """
    Đọc danh sách URL từ:
      - File .txt (mỗi dòng 1 URL)
      - File .csv  (tìm cột 'url' hoặc 'URL' hoặc cột đầu tiên chứa 'http')
    """
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy: {input_path}")

    suffix = path.suffix.lower()

    if suffix == ".txt":
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        urls  = [ln.strip() for ln in lines
                 if ln.strip().startswith("http")]
        log.info(f"📄  Đọc {len(urls)} URL từ {path.name}")
        return urls

    if suffix == ".csv":
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                df = pd.read_csv(path, encoding=enc, low_memory=False)
                df.columns = [c.strip().lower() for c in df.columns]
                break
            except Exception:
                continue
        else:
            raise ValueError(f"Không đọc được CSV: {input_path}")

        # Ưu tiên cột 'url', rồi cột bất kỳ chứa 'http'
        if "url" in df.columns:
            urls = df["url"].dropna().astype(str).tolist()
        else:
            for col in df.columns:
                sample = df[col].dropna().astype(str)
                if sample.str.startswith("http").any():
                    urls = sample[sample.str.startswith("http")].tolist()
                    break
            else:
                raise ValueError("CSV không có cột URL nào chứa 'http'")

        urls = [u.strip() for u in urls if u.strip().startswith("http")]
        # Lọc file output cũ (tránh re-process)
        urls = [u for u in urls if "master_clean" in u
                or "nguyencongpc.vn" in u]
        log.info(f"📄  Đọc {len(urls)} URL từ {path.name}")
        return urls

    raise ValueError(f"--input phải là .txt hoặc .csv (nhận: {suffix})")


# ══════════════════════════════════════════════════════════
# TẦNG 5 – PIPELINE CHÍNH
# ══════════════════════════════════════════════════════════

BASE_COLS = [
    "product_name", "product_code", "current_price",
    "url", "category", "source_shop", "updated_at",
]


def scrape_one(session: requests.Session, url: str) -> dict | None:
    """
    Cào 1 URL sản phẩm → dict {BASE_COLS + macro cols}.
    Trả None nếu không lấy được specs.
    """
    resp = polite_get(session, url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, "lxml")
    meta      = extract_product_meta(soup, url)
    spec_dict = extract_specs_from_page(resp.text)

    if not spec_dict:
        log.warning(f"  ⚠️  Không parse được spec: {url}")

    macro = build_macro_cols(spec_dict)
    return {**meta, **macro, "_spec_key_count": len(spec_dict)}


def log_product(row: dict, idx: int):
    """In đẹp thông tin 1 sản phẩm ra terminal."""
    print(f"\n  {'─'*66}")
    print(f"  #{idx:02d} │ {row.get('product_name','')[:60]}")
    print(f"       │ {row.get('url','')[:66]}")
    print(f"       │ Giá: {row.get('current_price','')}  "
          f"Keys: {row.get('_spec_key_count', 0)}")
    for col in ("Core_Specs", "Display_Specs", "Misc_Specs"):
        val = row.get(col, "")
        if val:
            entries = val.split(SEP)
            print(f"\n  📦 {col}:")
            for e in entries:
                print(f"       • {e}")
        else:
            print(f"\n  📦 {col}: (trống)")


def save_csv(records: list[dict], out_path: Path):
    """Lưu list record ra CSV (utf-8-sig để mở đẹp trên Excel)."""
    FINAL_COLS = BASE_COLS + ["Core_Specs", "Display_Specs", "Misc_Specs"]
    df = pd.DataFrame(records)
    # Chỉ giữ cột cần thiết, bỏ cột nội bộ _spec_key_count
    keep = [c for c in FINAL_COLS if c in df.columns]
    df[keep].to_csv(out_path, index=False, encoding="utf-8-sig")
    log.info(f"💾  Đã lưu {len(df)} dòng → {out_path}")


def run_pipeline(
    urls: list[str],
    out_path: Path,
    limit: int | None = None,
    verbose_log: bool = True,
) -> list[dict]:
    """
    Chạy pipeline cào + parse cho danh sách URL.
    limit=None → toàn bộ.
    """
    session = make_session()
    targets  = urls[:limit] if limit else urls
    records: list[dict] = []

    log.info(f"▶  Bắt đầu cào {len(targets)} URL → {out_path.name}")

    ok = fail = 0
    for i, url in enumerate(targets, start=1):
        log.info(f"[{i}/{len(targets)}] {url[:70]}")
        try:
            row = scrape_one(session, url)
            if row:
                records.append(row)
                ok += 1
                if verbose_log:
                    log_product(row, i)
            else:
                fail += 1
        except Exception as exc:
            log.error(f"  ❌ Lỗi không mong đợi [{url}]: {exc}")
            fail += 1

    # Lưu dù chỉ có 1 record (partial save)
    if records:
        save_csv(records, out_path)

    # Tổng kết
    print(f"\n{'═'*68}")
    print(f"  Hoàn thành: ✅ {ok} thành công  ❌ {fail} thất bại")
    print(f"  Coverage:")
    df = pd.DataFrame(records) if records else pd.DataFrame()
    for col in ("Core_Specs", "Display_Specs", "Misc_Specs"):
        if col in df.columns:
            n   = df[col].astype(bool).sum()
            pct = n / len(df) * 100 if len(df) else 0
            bar = "█" * int(pct // 5) + "░" * (20 - int(pct // 5))
            print(f"  {col:<16} [{bar}] {pct:.0f}%")
    print(f"{'═'*68}\n")

    return records


# ══════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(
        description="NguyenCongPC Macro-Grouping Scraper",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--mode", choices=["test", "full"], default="test",
        help=(
            "test = cào 5 sản phẩm, xuất nguyencong_test_output.csv\n"
            "full = cào toàn bộ,   xuất nguyencong_full_output.csv"
        ),
    )
    parser.add_argument(
        "--input", metavar="FILE",
        help="File .txt (mỗi dòng 1 URL) hoặc .csv (có cột 'url')",
    )
    parser.add_argument(
        "--outdir", default=".", metavar="DIR",
        help="Thư mục lưu file CSV output (mặc định: thư mục hiện tại)",
    )
    parser.add_argument(
        "--limit", type=int, default=None, metavar="N",
        help="Giới hạn số URL xử lý (ghi đè mặc định của --mode)",
    )
    args, _ = parser.parse_known_args()

    # ── Xác định output path ──────────────────────────────
    out_dir  = Path(args.outdir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp    = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = out_dir / (
        f"nguyencong_test_output_{stamp}.csv"
        if args.mode == "test"
        else f"nguyencong_full_output_{stamp}.csv"
    )

    limit = args.limit if args.limit else (5 if args.mode == "test" else None)

    # ── Lấy danh sách URL ────────────────────────────────
    if args.input:
        urls = load_urls_from_input(args.input)
    else:
        log.info("Không có --input → tự khám phá từ trang danh mục…")
        session  = make_session()
        urls: list[str] = []
        cat_limit = 1 if args.mode == "test" else len(DEFAULT_CATEGORIES)
        for cat in DEFAULT_CATEGORIES[:cat_limit]:
            urls.extend(discover_product_urls_from_category(session, cat))
            if limit and len(urls) >= limit * 3:
                break

    if not urls:
        log.error("Không tìm được URL nào để cào. Kết thúc.")
        sys.exit(1)

    log.info(f"Tổng URL sẽ xử lý: {len(urls) if not limit else min(len(urls), limit)}")

    # ── Chạy pipeline ─────────────────────────────────────
    run_pipeline(
        urls=urls,
        out_path=out_file,
        limit=limit,
        verbose_log=True,
    )


if __name__ == "__main__":
    main()