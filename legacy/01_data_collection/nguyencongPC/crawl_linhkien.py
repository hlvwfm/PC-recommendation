"""
╔══════════════════════════════════════════════════════════════════════════╗
║   NGUYỄN CÔNG PC SCRAPER  v2.0  —  Tối ưu cho Machine Learning          ║
║   Shop   : NguyenCongPC.vn                                               ║
║   Output : url · product_name · current_price · product_code            ║
║            category · specifications (JSON) · updated_at                ║
║   Tính năng: Smart Resume · Real-time CSV · tqdm · Checkpoint            ║
║              3-tier spec extraction · Whitelist/Blacklist filter         ║
╚══════════════════════════════════════════════════════════════════════════╝

Cài đặt:
    pip install playwright pandas tqdm
    python -m playwright install chromium

Chạy:
    python crawl_nguyencong.py

Đầu vào : D:\\DACSM\\NGUYENCONG\\data\\input\\urls_nc_laptop.csv  (cột 'url')
Đầu ra  : D:\\DACSM\\NGUYENCONG\\data\\output\\nc_laptop_full.csv
"""

import asyncio
import csv
import json
import os
import re
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright, BrowserContext, Page
from tqdm.asyncio import tqdm as atqdm

# ─────────────────────────────────────────────────────────────────────────
# ⚙️  CẤU HÌNH — CHỈ SỬA PHẦN NÀY KHI ĐỔI NHÓM SẢN PHẨM
# ─────────────────────────────────────────────────────────────────────────
INPUT_FILE  = r"D:\DACSM\nguyencongPC\data\input\urls_nc_linhkien.csv"
OUTPUT_FILE = r"D:\DACSM\nguyencongPC\data\output\nc_linhkien_full.csv"

# ┌──────────────────────────────────────────────────────────────────┐
# │  TEST_MODE = True   → cào 10 sp, lưu vào TEST_OUTPUT_FILE       │
# │  TEST_MODE = False  → cào toàn bộ, lưu vào OUTPUT_FILE          │
# └──────────────────────────────────────────────────────────────────┘
TEST_MODE        = False        # ← ĐỔI True / False TẠI ĐÂY
TEST_LIMIT       = 10
TEST_OUTPUT_FILE = r"D:\DACSM\nguyencongPC\data\output\nc_linhkien_test_10.csv"

# ── Hiệu năng ────────────────────────────────────────────────────────────
MAX_CONCURRENT_TABS = 10
PAGE_TIMEOUT        = 45_000
ELEM_TIMEOUT        = 10_000
SPEC_TIMEOUT        = 6_000

# ── Checkpoint ────────────────────────────────────────────────────────────
CHECKPOINT_EVERY = 100
CHECKPOINT_DIR   = r"D:\DACSM\nguyencongPC\data\output\checkpoints"

# ── Schema CSV ────────────────────────────────────────────────────────────
OUTPUT_COLS = [
    "url", "product_name", "current_price",
    "product_code", "category", "specifications", "updated_at",
]

# ─────────────────────────────────────────────────────────────────────────
# 🔍  BỘ LỌC DỮ LIỆU — WHITELIST & BLACKLIST
#     Áp dụng khi bóc bảng thông số (Tầng 2)
#     Mục đích: loại bỏ rác, chỉ giữ trường có ý nghĩa cho ML
# ─────────────────────────────────────────────────────────────────────────

# CHỈ LẤY nếu key chứa bất kỳ từ khóa nào dưới đây (không phân biệt hoa/thường)
SPEC_WHITELIST: list[str] = [
    "hãng", "hang",
    "model",
    "loại", "loai",
    "kích thước", "kich thuoc", "inch",
    "độ phân giải", "do phan giai", "resolution",
    "tần số", "tan so", "hz", "refresh",
    "tấm nền", "tam nen", "panel", "ips", "va", "tn", "oled",
    "cpu", "bộ xử lý", "bo xu ly", "processor", "chip",
    "ram", "bộ nhớ", "bo nho", "memory",
    "vga", "card đồ họa", "card do hoa", "gpu", "đồ họa",
    "ổ cứng", "o cung", "storage", "ssd", "hdd", "nvme",
    "cổng kết nối", "cong ket noi", "port", "kết nối", "ket noi",
    "màn hình", "man hinh", "screen", "display",
    "pin", "battery", "mah", "whr",
    "hệ điều hành", "he dieu hanh", "os", "windows",
    "bàn phím", "ban phim", "keyboard",
    "webcam", "camera",
    "trọng lượng", "trong luong", "weight",
    "bảo hành", "bao hanh", "warranty",
]

# TUYỆT ĐỐI BỎ QUA nếu key chứa bất kỳ từ nào dưới đây
SPEC_BLACKLIST: list[str] = [
    "đánh giá", "danh gia", "review",
    "email",
    "tên bạn", "ten ban", "họ tên", "ho ten",
    "bình luận", "binh luan", "comment",
    "lượt xem", "luot xem", "view",
    "năng lượng", "nang luong", "energy",
    "điện áp", "dien ap", "voltage",
    "kích thước hộp", "kich thuoc hop", "box size",
    "khóa kensington", "khoa kensington", "kensington",
    "captcha", "xác nhận", "xac nhan",
    "nhập", "nhap",
    "gửi", "gui",
    "đăng ký", "dang ky",
    "mua hàng", "mua hang",
]


def should_keep_spec(key: str) -> bool:
    """
    Kiểm tra xem một trường thông số có nên giữ lại không.

    Logic:
        1. Nếu key khớp với BLACKLIST → loại bỏ ngay (ưu tiên cao nhất)
        2. Nếu WHITELIST rỗng → giữ tất cả (chế độ không lọc)
        3. Nếu key khớp với WHITELIST → giữ lại
        4. Không khớp WHITELIST → loại bỏ
    """
    key_lower = key.lower()

    # Blacklist luôn thắng
    for black in SPEC_BLACKLIST:
        if black in key_lower:
            return False

    # Nếu không có whitelist thì giữ tất cả những gì qua blacklist
    if not SPEC_WHITELIST:
        return True

    # Chỉ giữ nếu match whitelist
    for white in SPEC_WHITELIST:
        if white in key_lower:
            return True

    return False


# ─────────────────────────────────────────────────────────────────────────
# 🔒  THREAD-SAFE CSV WRITER
# ─────────────────────────────────────────────────────────────────────────
class CsvWriter:
    def __init__(self, path: str, columns: list[str]):
        self._path = path
        self._cols = columns
        self._lock = threading.Lock()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if not Path(path).exists() or Path(path).stat().st_size == 0:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, fieldnames=columns, extrasaction="ignore").writeheader()

    def append(self, row: dict) -> None:
        with self._lock:
            with open(self._path, "a", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=self._cols, extrasaction="ignore")
                w.writerow(row)
                f.flush()
                os.fsync(f.fileno())


# ─────────────────────────────────────────────────────────────────────────
# 💾  CHECKPOINT
# ─────────────────────────────────────────────────────────────────────────
_ckpt_lock = threading.Lock()

def save_checkpoint(output_file: str, count: int) -> None:
    with _ckpt_lock:
        try:
            Path(CHECKPOINT_DIR).mkdir(parents=True, exist_ok=True)
            dest = Path(CHECKPOINT_DIR) / f"ckpt_{count:05d}.csv"
            shutil.copy2(output_file, dest)
            print(f"\n  💾 Checkpoint [{count}] → {dest}")
        except Exception as e:
            print(f"\n  ⚠️  Checkpoint lỗi: {e}")


# ─────────────────────────────────────────────────────────────────────────
# 🔁  SMART RESUME
# ─────────────────────────────────────────────────────────────────────────
def load_pending_urls(input_file: str, output_file: str) -> list[str]:
    if not Path(input_file).exists():
        raise FileNotFoundError(f"Không tìm thấy file đầu vào: '{input_file}'")

    df = pd.read_csv(input_file)
    url_col = next(
        (c for c in df.columns if c.lower() in ("url", "link", "product_url")), None
    )
    if not url_col:
        raise ValueError(f"File '{input_file}' không có cột 'url'")

    all_urls = df[url_col].dropna().str.strip().unique().tolist()

    done: set[str] = set()
    if Path(output_file).exists() and Path(output_file).stat().st_size > 0:
        try:
            df_done = pd.read_csv(output_file, encoding="utf-8-sig", usecols=["url"])
            done = set(df_done["url"].dropna().str.strip())
        except Exception:
            pass

    pending = [u for u in all_urls if u not in done]
    print(f"  📋 Tổng URL     : {len(all_urls):,}")
    print(f"  ✅ Đã cào xong  : {len(done):,}  (bỏ qua)")
    print(f"  🔄 Cần cào      : {len(pending):,}")
    return pending


# ─────────────────────────────────────────────────────────────────────────
# 🧹  TIỆN ÍCH
# ─────────────────────────────────────────────────────────────────────────
def clean_price(text: str) -> int:
    """Regex chỉ giữ lại chữ số → int VNĐ. 'Liên hệ' → 0."""
    if not text:
        return 0
    if re.search(r"liên\s*hệ|contact", text, re.IGNORECASE):
        return 0
    digits = re.sub(r"[^\d]", "", text)
    return int(digits) if digits else 0


def infer_category(name: str, url: str) -> str:
    text = (url + " " + name).lower()
    if any(k in text for k in ["laptop", "notebook", "macbook"]):
        return "Laptop Gaming" if any(k in text for k in ["gaming", "game"]) else (
            "MacBook" if "macbook" in text else "Laptop"
        )
    if any(k in text for k in ["man-hinh", "monitor", "màn hình"]):
        return "Monitor"
    if any(k in text for k in ["cpu", "bo-vi-xu-ly", "core-i", "ryzen"]):
        return "CPU"
    if any(k in text for k in ["vga", "card-man-hinh", "rtx", "gtx", "rx-"]):
        return "VGA"
    if re.search(r'\bram\b|ddr[45]', text):
        return "RAM"
    if any(k in text for k in ["ssd", "nvme"]):
        return "SSD"
    if "hdd" in text:
        return "HDD"
    if any(k in text for k in ["mainboard", "bo-mach"]):
        return "Mainboard"
    if any(k in text for k in ["nguon", "psu"]):
        return "PSU"
    if any(k in text for k in ["tan-nhiet", "cooler"]):
        return "Cooling"
    if any(k in text for k in ["/case", "vo-may"]):
        return "Case"
    return "Linh kiện khác"


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  TRÍCH XUẤT THÔNG SỐ — 3 TẦNG
# ─────────────────────────────────────────────────────────────────────────

# ── TẦNG 1: PC Build — ul#js-summary li ──────────────────────────────────
async def extract_specs_tier1_build(page: Page) -> dict[str, str]:
    """
    Tầng 1: Dành cho trang PC Build (danh sách linh kiện).
    Mỗi <li> trong ul#js-summary là 1 dòng linh kiện sạch.

    Cấu trúc thường gặp:
        <ul id="js-summary">
          <li>CPU: Intel Core i5-13400F</li>
          <li>RAM: Kingston 16GB DDR4 3200MHz</li>
          ...
        </ul>

    Lưu dưới dạng {"CPU": "Intel Core i5-13400F", "RAM": "..."} sau khi
    tách dấu ':'. Nếu không có ':' → lưu nguyên với key tự động.
    """
    specs: dict[str, str] = {}
    try:
        await page.wait_for_selector("ul#js-summary li", timeout=SPEC_TIMEOUT)
        items = await page.locator("ul#js-summary li").all()
        for item in items:
            text = (await item.inner_text()).strip()
            if not text:
                continue
            if ":" in text:
                parts = text.split(":", 1)
                k = parts[0].strip()
                v = parts[1].strip()
                if k:
                    specs[k] = v
            else:
                specs[f"Linh kiện {len(specs) + 1}"] = text
    except Exception:
        pass
    return specs


# ── TẦNG 2: Màn hình / Linh kiện — bảng trong div container ─────────────
async def extract_specs_tier2_table(page: Page) -> dict[str, str]:
    """
    Tầng 2: Bóc bảng thông số kỹ thuật.
    Áp dụng Whitelist + Blacklist để lọc dữ liệu sạch cho ML.

    Container theo độ ưu tiên:
        1. div.box-product-summary table
        2. div.product-params table
        3. div.product-specifications table
        4. table bất kỳ trên trang
    """
    specs: dict[str, str] = {}

    container_selectors = [
        ".box-product-summary",
        ".product-params",
        ".product-specifications",
        "[class*='product-summary']",
        "[class*='product-params']",
        "[class*='spec']",
    ]

    rows_locator = None
    for cont_sel in container_selectors:
        try:
            await page.wait_for_selector(f"{cont_sel} table", timeout=SPEC_TIMEOUT)
            candidate = page.locator(f"{cont_sel} table tr")
            if await candidate.count() > 0:
                rows_locator = candidate
                break
        except Exception:
            continue

    # Fallback: bất kỳ table nào
    if rows_locator is None:
        try:
            await page.wait_for_selector("table tr", timeout=2_000)
            rows_locator = page.locator("table tr")
        except Exception:
            return specs

    # ── Duyệt hàng, áp dụng filter ───────────────────────────────────
    current_group = "Thông số kỹ thuật"
    try:
        rows = await rows_locator.all()
        for row in rows:
            th_els = await row.locator("th").all()
            td_els = await row.locator("td").all()

            # Header nhóm
            if len(th_els) >= 1 and len(td_els) == 0:
                current_group = (await th_els[0].inner_text()).strip() or current_group
                continue

            # td colspan → tiêu đề nhóm
            if len(td_els) == 1:
                colspan = await td_els[0].get_attribute("colspan")
                if colspan and int(colspan) > 1:
                    current_group = (await td_els[0].inner_text()).strip() or current_group
                continue

            # Hàng Key-Value: td[0] + td[1]
            if len(td_els) >= 2:
                key = (await td_els[0].inner_text()).strip()
                val = (await td_els[1].inner_text()).strip()
                val = re.sub(r"\s{2,}", " ", val.replace("\n", " ")).strip()

                # ── Áp dụng Whitelist / Blacklist ────────────────────
                if key and len(key) < 120 and should_keep_spec(key):
                    specs[f"{current_group} > {key}"] = val
                continue

            # Dạng th + td
            if len(th_els) == 1 and len(td_els) == 1:
                key = (await th_els[0].inner_text()).strip()
                val = (await td_els[0].inner_text()).strip()
                val = re.sub(r"\s{2,}", " ", val.replace("\n", " ")).strip()
                if key and len(key) < 120 and should_keep_spec(key):
                    specs[f"{current_group} > {key}"] = val

    except Exception:
        pass

    return specs


# ── TẦNG 3: Fallback — li dạng "Key: Value" ──────────────────────────────
async def extract_specs_tier3_list(page: Page) -> dict[str, str]:
    """
    Tầng 3: Bóc từ li hoặc p dạng 'Key: Value' trong mô tả sản phẩm.
    Cũng áp dụng Whitelist/Blacklist.
    """
    specs: dict[str, str] = {}
    try:
        items = await page.locator(
            ".product-detail-info li, .product-info li, "
            ".short-desc li, .product-content li"
        ).all()
        for item in items:
            text = (await item.inner_text()).strip()
            if not text or len(text) > 200:
                continue
            if ":" in text:
                parts = text.split(":", 1)
                k = parts[0].strip()
                v = parts[1].strip()
                if k and len(k) < 100 and should_keep_spec(k):
                    specs[k] = v
    except Exception:
        pass
    return specs


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  TRÍCH XUẤT SKU — từ nút addProductToCart
# ─────────────────────────────────────────────────────────────────────────
async def extract_sku_nguyencong(page: Page) -> str:
    """
    Nguyễn Công PC có 2 cách lấy SKU:

    Cách 1 (ưu tiên): Selector class .color-primary hoặc .pro-sku
        VD: "Mã sản phẩm: NC-LAP-001"

    Cách 2 (fallback): Trích ID từ hàm addProductToCart trong href/onclick
        VD: href="javascript:addProductToCart(25410)"
             onclick="addProductToCart(25410)"
        → SKU = "25410"
    """
    # ── Cách 1: Selector text trực tiếp ─────────────────────────────
    sku_selectors = [
        ".pro-sku",
        "[class*='pro-sku']",
        "[class*='product-sku']",
        "[class*='product-code']",
        ".color-primary",
    ]
    for sel in sku_selectors:
        try:
            el = page.locator(sel).first
            if await el.count() > 0:
                txt = (await el.inner_text()).strip()
                if txt and len(txt) < 100:
                    # Bóc phần sau dấu ':'
                    m = re.search(
                        r'(?:Mã\s*(?:sản\s*phẩm|SP)|SKU|Code|Mã)[:\s#]+(.+)',
                        txt, re.IGNORECASE
                    )
                    code = m.group(1).strip() if m else txt.strip()
                    if code:
                        return code
        except Exception:
            continue

    # ── Cách 2: Trích ID từ addProductToCart ─────────────────────────
    try:
        # Lấy nội dung HTML của trang để tìm pattern
        html_snippet = await page.evaluate(
            """() => {
                const els = Array.from(document.querySelectorAll(
                    'a[href*="addProductToCart"], [onclick*="addProductToCart"]'
                ));
                return els.map(el => el.getAttribute('href') || el.getAttribute('onclick')).join('|');
            }"""
        )
        if html_snippet:
            m = re.search(r'addProductToCart\s*\(\s*(\d+)', html_snippet)
            if m:
                return m.group(1).strip()
    except Exception:
        pass

    return "N/A"


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  SCRAPER CHÍNH — Cào 1 URL
# ─────────────────────────────────────────────────────────────────────────
async def scrape_one(context: BrowserContext, url: str, sem: asyncio.Semaphore) -> dict:
    result = {col: "N/A" for col in OUTPUT_COLS}
    result.update({
        "url"           : url,
        "current_price" : 0,
        "specifications": "{}",
        "updated_at"    : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })

    async with sem:
        page: Page = await context.new_page()

        # ── Chặn image / media / font để nhẹ RAM ─────────────────────
        async def block_heavy(route):
            if route.request.resource_type in ("image", "media", "font"):
                await route.abort()
            else:
                await route.continue_()
        await page.route("**/*", block_heavy)

        await page.set_extra_http_headers({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
        })

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT)

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 1: TÊN SẢN PHẨM
            # NguyenCong: h1.product-name
            # ════════════════════════════════════════════════════════
            name_selectors = [
                "h1.product-name",            # Selector chính v2
                ".product-details-info h1",
                "h1.pro-name",
                ".product-detail h1",
                ".product-info h1",
                "h1",
            ]
            for sel in name_selectors:
                try:
                    await page.wait_for_selector(sel, timeout=ELEM_TIMEOUT)
                    txt = (await page.locator(sel).first.inner_text()).strip()
                    if txt:
                        result["product_name"] = txt
                        break
                except Exception:
                    continue

            if result["product_name"] == "N/A":
                try:
                    og = await page.get_attribute('meta[property="og:title"]', "content")
                    result["product_name"] = (og or "N/A").strip()
                except Exception:
                    pass

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 2: GIÁ HIỆN TẠI
            # NguyenCong: .price-detail
            # Regex chỉ giữ lại số nguyên. "Liên hệ" → 0
            # ════════════════════════════════════════════════════════
            price_selectors = [
                ".price-detail",              # Selector chính v2
                ".current-price",
                ".pro-price .price",
                ".pro-price",
                "[class*='price-detail']",
                "[class*='current-price']",
                "[class*='price-sale']",
                ".product-price .price",
            ]
            for sel in price_selectors:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = await el.inner_text()
                        result["current_price"] = clean_price(txt)
                        break
                except Exception:
                    continue

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 3: MÃ SẢN PHẨM (SKU)
            # Ưu tiên: .pro-sku / .color-primary
            # Fallback: addProductToCart(ID) trong href/onclick
            # ════════════════════════════════════════════════════════
            result["product_code"] = await extract_sku_nguyencong(page)

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 4: CATEGORY
            # ════════════════════════════════════════════════════════
            result["category"] = infer_category(result["product_name"], url)

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 5: THÔNG SỐ KỸ THUẬT — 3 TẦNG
            #
            #   Tầng 1 → ul#js-summary li   (PC Build — linh kiện)
            #   Tầng 2 → .box-product-summary / .product-params table
            #            + Whitelist / Blacklist filter
            #   Tầng 3 → .product-info li   (fallback mô tả ngắn)
            # ════════════════════════════════════════════════════════

            # Cuộn xuống để lazy-load nội dung
            await page.evaluate(
                "window.scrollTo({top: document.body.scrollHeight * 0.5, "
                "behavior: 'smooth'})"
            )
            await page.wait_for_timeout(700)

            # ── Tầng 1: PC Build ─────────────────────────────────────
            specs = await extract_specs_tier1_build(page)

            # ── Tầng 2: Bảng thông số (có filter) ────────────────────
            if not specs:
                specs = await extract_specs_tier2_table(page)

            # ── Tầng 3: Fallback list item ────────────────────────────
            if not specs:
                specs = await extract_specs_tier3_list(page)

            result["specifications"] = json.dumps(specs, ensure_ascii=False)
            result["updated_at"]     = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        except Exception:
            pass
        finally:
            await page.close()

    return result


# ─────────────────────────────────────────────────────────────────────────
# 🚀  MAIN
# ─────────────────────────────────────────────────────────────────────────
async def main():
    print("╔══════════════════════════════════════════════════════════╗")
    print("║   NGUYỄN CÔNG PC SCRAPER  v2.0  —  BẮT ĐẦU              ║")
    print("╚══════════════════════════════════════════════════════════╝")

    Path(INPUT_FILE).parent.mkdir(parents=True, exist_ok=True)
    Path(OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)

    print(f"\n📂 Input : {INPUT_FILE}")
    print(f"📁 Output: {OUTPUT_FILE}")
    print(f"🔍 Filter: Whitelist {len(SPEC_WHITELIST)} từ · Blacklist {len(SPEC_BLACKLIST)} từ")

    try:
        pending_urls = load_pending_urls(INPUT_FILE, OUTPUT_FILE)
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ {e}"); return

    if not pending_urls:
        print("✅ Tất cả URL đã được cào. Không có gì cần làm."); return

    if TEST_MODE:
        pending_urls  = pending_urls[:TEST_LIMIT]
        active_output = TEST_OUTPUT_FILE
        Path(TEST_OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)
        print(f"\n🛠️  TEST MODE: Cào {len(pending_urls)} sp → {TEST_OUTPUT_FILE}")
    else:
        active_output = OUTPUT_FILE
        print(f"\n🚀 FULL MODE: Cào {len(pending_urls):,} sp → {OUTPUT_FILE}")

    writer = CsvWriter(active_output, OUTPUT_COLS)
    stats  = {"ok": 0, "no_price": 0, "error": 0}
    start  = time.time()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox", "--disable-dev-shm-usage",
                "--disable-gpu", "--disable-blink-features=AutomationControlled",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="vi-VN",
            extra_http_headers={"Accept-Language": "vi-VN,vi;q=0.9"},
        )
        await context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )

        sem   = asyncio.Semaphore(MAX_CONCURRENT_TABS)
        tasks = [scrape_one(context, url, sem) for url in pending_urls]

        with atqdm(total=len(pending_urls), desc="NguyenCong",
                   unit="sp", ncols=90, colour="green") as pbar:
            for coro in asyncio.as_completed(tasks):
                result = await coro
                name   = result["product_name"]

                if name not in ("N/A", ""):
                    stats["ok" if result["current_price"] > 0 else "no_price"] += 1
                else:
                    stats["error"] += 1

                writer.append(result)

                total_done = sum(stats.values())
                if (not TEST_MODE and CHECKPOINT_EVERY > 0
                        and total_done % CHECKPOINT_EVERY == 0):
                    threading.Thread(
                        target=save_checkpoint,
                        args=(active_output, total_done), daemon=True
                    ).start()

                pbar.set_postfix({
                    "✅": stats["ok"], "⚠": stats["no_price"], "❌": stats["error"]
                }, refresh=True)
                pbar.update(1)

        await browser.close()

    elapsed = time.time() - start
    h, m, s = int(elapsed // 3600), int((elapsed % 3600) // 60), int(elapsed % 60)
    rate = sum(stats.values()) / elapsed * 60 if elapsed > 0 else 0

    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║          KẾT QUẢ — NGUYỄN CÔNG PC  v2.0                 ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  ✅ Đủ dữ liệu (tên + giá)  : {stats['ok']:>6,}                  ║")
    print(f"║  ⚠️  Có tên, giá = 0 (L/H)   : {stats['no_price']:>6,}                  ║")
    print(f"║  ❌ Không lấy được gì        : {stats['error']:>6,}                  ║")
    print(f"║  ⏱️  Thời gian               : {h:02d}:{m:02d}:{s:02d}               ║")
    print(f"║  🚀 Tốc độ                  : {rate:>6.1f} sp/phút           ║")
    print(f"║  📁 {Path(active_output).name:<50}║")
    print("╚══════════════════════════════════════════════════════════╝")

    if Path(active_output).exists():
        try:
            df_p = pd.read_csv(active_output, encoding="utf-8-sig")
            if not df_p.empty:
                size_mb = Path(active_output).stat().st_size / 1_048_576
                print(f"\n  📊 Tổng dòng: {len(df_p):,}  |  {size_mb:.2f} MB")
                print("\n📋 PREVIEW 5 DÒNG ĐẦU:")
                print(df_p[["product_name", "category",
                             "current_price", "product_code", "updated_at"]]
                      .head(5).to_string(index=False))
                print("\n📊 Phân bổ category:")
                print(df_p["category"].value_counts().to_string())
        except Exception:
            pass

    if TEST_MODE:
        print(f"\n💡 Test OK? Đổi TEST_MODE = False rồi chạy lại để cào full.")
    else:
        print(f"\n💡 Dữ liệu đầy đủ tại: {OUTPUT_FILE}")


if __name__ == "__main__":
    asyncio.run(main())