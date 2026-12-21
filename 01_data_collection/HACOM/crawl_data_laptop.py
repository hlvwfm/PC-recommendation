"""
╔══════════════════════════════════════════════════════════════════════════╗
║   HACOM DETAIL SCRAPER  v1.0                                             ║
║   Stack : async_playwright  →  BeautifulSoup  →  Pandas                 ║
║                                                                          ║
║   Đầu vào (4 file CSV có sẵn, đặt cùng thư mục script):                 ║
║     urls_hc_laptop.csv    →  1691 URLs  →  hc_laptop_details.csv        ║
║     urls_hc_linhkien.csv  →  1317 URLs  →  hc_linhkien_details.csv      ║
║     urls_hc_monitor.csv   →    79 URLs  →  hc_monitor_details.csv       ║
║     urls_hc_pc_build.csv  →    33 URLs  →  hc_pc_build_details.csv      ║
║                                                                          ║
║   9 cột output bắt buộc:                                                 ║
║     url · product_name · current_price · original_price                 ║
║     discount_percent · product_code · category                          ║
║     specifications (JSON) · updated_at                                  ║
║                                                                          ║
║   Tính năng:                                                             ║
║     ✅ Smart Resume      — skip URL đã cào                               ║
║     ✅ Real-time CSV     — ghi ngay, không mất data khi crash            ║
║     ✅ Checkpoint        — snapshot mỗi 50 sản phẩm                      ║
║     ✅ TEST MODE         — cào 5 URL/file → *_test.csv riêng             ║
║     ✅ domcontentloaded  — đúng theo yêu cầu Anti-Crash                  ║
║     ✅ wait_for_timeout  — chờ JS render xong (2500ms)                   ║
║     ✅ text-[24px]       — Tailwind class selector cho giá               ║
╚══════════════════════════════════════════════════════════════════════════╝

Cài đặt:
    pip install playwright beautifulsoup4 pandas tqdm lxml
    python -m playwright install chromium

Chạy:
    python hacom_detail_scraper.py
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
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, BrowserContext, Page
from tqdm.asyncio import tqdm as atqdm

# ═════════════════════════════════════════════════════════════════════════
# ⚙️  CẤU HÌNH — CHỈ SỬA PHẦN NÀY
# ═════════════════════════════════════════════════════════════════════════

# ┌──────────────────────────────────────────────────────────────────────┐
# │  TEST_MODE = True  → cào TEST_LIMIT URL đầu/file → *_test.csv       │
# │  TEST_MODE = False → cào toàn bộ               → *_details.csv     │
# └──────────────────────────────────────────────────────────────────────┘
TEST_MODE  = False
TEST_LIMIT = 5

# ── Hiệu năng ─────────────────────────────────────────────────────────────
MAX_TABS         = 20          # Tab chạy song song — tăng 8-10 nếu mạng tốt
PAGE_TIMEOUT     = 60_000     # ms — [LUẬT 1] timeout page.goto()
JS_RENDER_WAIT   = 2_500      # ms — [LUẬT 1] chờ JS/Tailwind render xong

# ── Checkpoint ────────────────────────────────────────────────────────────
CHECKPOINT_EVERY = 50
CHECKPOINT_DIR   = "data/output/hacom/checkpoints"

# ── Thư mục output ────────────────────────────────────────────────────────
OUTPUT_DIR = "data/output/hacom"

# ── 4 jobs: input_file → output_file ─────────────────────────────────────
JOBS = [
    {
        "input"    : "urls_hc_laptop.csv",
        "out_full" : "hc_laptop_details.csv",
        "out_test" : "hc_laptop_test.csv",
        "category" : "Laptop",
    },
    {
        "input"    : "urls_hc_linhkien.csv",
        "out_full" : "hc_linhkien_details.csv",
        "out_test" : "hc_linhkien_test.csv",
        "category" : "Linh kiện",
    },
    {
        "input"    : "urls_hc_monitor.csv",
        "out_full" : "hc_monitor_details.csv",
        "out_test" : "hc_monitor_test.csv",
        "category" : "Monitor",
    },
    {
        "input"    : "urls_hc_pc_build.csv",
        "out_full" : "hc_pc_build_details.csv",
        "out_test" : "hc_pc_build_test.csv",
        "category" : "PC Build",
    },
]

# ── 9 cột output bắt buộc (thứ tự cố định) ───────────────────────────────
OUTPUT_COLS = [
    "url",
    "product_name",
    "current_price",       # int VNĐ
    "original_price",      # int VNĐ
    "discount_percent",    # float %
    "product_code",
    "category",
    "specifications",      # JSON string
    "updated_at",
]


# ═════════════════════════════════════════════════════════════════════════
# 📝  REAL-TIME CSV WRITER  (thread-safe)
# ═════════════════════════════════════════════════════════════════════════
class CsvWriter:
    """
    Ghi từng dòng vào CSV ngay lập tức sau khi cào xong.
    threading.Lock + os.fsync() → an toàn khi crash giữa chừng.
    """
    def __init__(self, path: str):
        self._path = path
        self._lock = threading.Lock()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Tạo header nếu file chưa tồn tại hoặc rỗng
        if not Path(path).exists() or Path(path).stat().st_size == 0:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, fieldnames=OUTPUT_COLS,
                               extrasaction="ignore").writeheader()

    def append(self, row: dict) -> None:
        with self._lock:
            with open(self._path, "a", newline="", encoding="utf-8-sig") as f:
                csv.DictWriter(f, fieldnames=OUTPUT_COLS,
                               extrasaction="ignore").writerow(row)
                f.flush()
                os.fsync(f.fileno())


# ═════════════════════════════════════════════════════════════════════════
# 💾  CHECKPOINT  (daemon thread — không block vòng lặp chính)
# ═════════════════════════════════════════════════════════════════════════
_ckpt_lock = threading.Lock()

def save_checkpoint(src: str, count: int) -> None:
    """Chạy trong daemon thread → snapshot CSV hiện tại vào thư mục checkpoint."""
    def _do():
        with _ckpt_lock:
            try:
                Path(CHECKPOINT_DIR).mkdir(parents=True, exist_ok=True)
                stem = Path(src).stem
                dest = Path(CHECKPOINT_DIR) / f"ckpt_{stem}_{count:05d}.csv"
                shutil.copy2(src, dest)
                print(f"\n  💾 Checkpoint [{count}] → {dest.name}")
            except Exception as e:
                print(f"\n  ⚠️  Checkpoint lỗi: {e}")
    threading.Thread(target=_do, daemon=True).start()


# ═════════════════════════════════════════════════════════════════════════
# 🔁  SMART RESUME
# ═════════════════════════════════════════════════════════════════════════
def load_pending(input_file: str, output_file: str) -> list[str]:
    """
    Đọc URL từ input CSV, trừ đi URL đã có trong output CSV.
    Dùng set() → kiểm tra O(1), nhanh dù có 100k URL.
    """
    df = pd.read_csv(input_file, encoding="utf-8-sig")

    # Tìm cột URL linh hoạt (url / link / product_url)
    url_col = next(
        (c for c in df.columns if c.lower() in ("url", "link", "product_url")),
        None
    )
    if not url_col:
        raise ValueError(f"'{input_file}' không có cột 'url'")

    all_urls = df[url_col].dropna().str.strip().unique().tolist()

    done: set[str] = set()
    if Path(output_file).exists() and Path(output_file).stat().st_size > 0:
        try:
            df_done = pd.read_csv(output_file, encoding="utf-8-sig", usecols=["url"])
            done = set(df_done["url"].dropna().str.strip())
        except Exception:
            pass  # file corrupt → cào lại từ đầu

    pending = [u for u in all_urls if u not in done]
    skipped = len(all_urls) - len(pending)
    if skipped:
        print(f"  ⏭️  Bỏ qua {skipped:,} URL đã cào")
    print(f"  🔄 Cần cào: {len(pending):,} URL")
    return pending


# ═════════════════════════════════════════════════════════════════════════
# 🧹  TIỆN ÍCH
# ═════════════════════════════════════════════════════════════════════════
def to_int_price(text: str) -> int:
    """'15.990.000đ' | '15,990,000 ₫' → 15990000  |  'Liên hệ' → 0"""
    if not text:
        return 0
    if re.search(r"liên\s*hệ|contact|call", text, re.IGNORECASE):
        return 0
    return int(re.sub(r"[^\d]", "", text) or "0")


def clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s{2,}", " ", text.replace("\n", " ").replace("\xa0", " ")).strip()


def infer_category(name: str, url: str) -> str:
    """
    Suy ra danh mục từ URL slug (ưu tiên) + tên sản phẩm.
    PC Build check trước Laptop để tránh nhầm URL có chữ 'cpu'/'ram'.
    """
    text = (url + " " + name).lower()

    # PC Build
    if re.search(r"bo-mini-pc|mini-pc|pc-hacom|pc-gaming|pc-van-phong|pc-do-hoa|bo-pc", text):
        return "PC Build"
    # Phụ kiện Laptop — check TRƯỚC laptop (pin-laptop chứa 'laptop')
    if re.search(r"pin-laptop|adapter-laptop|sac-laptop|de-tan-nhiet-laptop|phu-kien-laptop", text):
        return "Phụ kiện Laptop"
    # Laptop
    if re.search(r"laptop|notebook|macbook", text):
        if "gaming" in text or "game" in text:
            return "Laptop Gaming"
        return "MacBook" if "macbook" in text else "Laptop"
    # Màn hình
    if re.search(r"man-hinh|monitor", text):
        return "Monitor"
    # Linh kiện
    if re.search(r"mainboard|bo-mach-chu|z490|z690|z790|b660|b760|x570|b550", text):
        return "Mainboard"
    if re.search(r"/cpu-|/bo-vi-xu-ly|core-i\d|ryzen-\d|celeron|pentium", text):
        return "CPU"
    if re.search(r"/vga-|card-man-hinh|rtx-|gtx-|rx-\d|arc-", text):
        return "VGA"
    if re.search(r"\bram-|\bram\b|ddr[45]-|so-dimm", text):
        return "RAM"
    if re.search(r"ssd-|nvme|m\.2-|m2-ssd", text):
        return "SSD"
    if re.search(r"o-cung-hdd|hdd-|hard-disk", text):
        return "HDD"
    if re.search(r"nguon-|psu-|power-supply", text):
        return "PSU"
    if re.search(r"tan-nhiet|cooler-|aio-", text):
        return "Cooling"
    if re.search(r"/case-|vo-may-tinh|thung-may", text):
        return "Case"
    if re.search(r"ban-phim|keyboard", text):
        return "Bàn phím"
    if re.search(r"chuot|mouse", text):
        return "Chuột"
    if re.search(r"tai-nghe|headset|headphone", text):
        return "Tai nghe"
    if re.search(r"loa-|speaker", text):
        return "Loa"
    return "Linh kiện khác"


# ═════════════════════════════════════════════════════════════════════════
# 🔍  BÓC TÁCH DỮ LIỆU TỪ BS4
# ═════════════════════════════════════════════════════════════════════════
def parse_name(soup: BeautifulSoup) -> str:
    """Tên sản phẩm: h1.product-name → h1 → og:title"""
    for sel in ["h1.product-name", "h1.product-detail-name", "h1"]:
        el = soup.select_one(sel)
        if el:
            txt = clean_text(el.get_text())
            if txt:
                return txt
    # og:title fallback
    og = soup.find("meta", property="og:title")
    return og["content"].strip() if og and og.get("content") else "N/A"


def parse_current_price(soup: BeautifulSoup) -> int:
    """
    [LUẬT 2] Giá hiện tại: <p class*="text-[24px]"> — Hacom dùng Tailwind CSS.
    Fallback thêm các selector truyền thống của OpenCart.
    """
    # [LUẬT 2] Tailwind class selector — yêu cầu bắt buộc
    el = soup.find("p", class_=lambda c: c and "text-[24px]" in c)
    if el:
        price = to_int_price(el.get_text(strip=True))
        if price > 0:
            return price

    # Fallback OpenCart chuẩn
    for sel in [
        "span.price-new",
        ".p-price .price-new",
        ".price-new",
        "[class*='price-new']",
        ".giaban",                  # Hacom Laptop cũ
        ".price-current",
        "[class*='price-detail']",
        "[class*='current-price']",
    ]:
        el = soup.select_one(sel)
        if el:
            price = to_int_price(el.get_text(strip=True))
            if price > 0:
                return price
    return 0


def parse_original_price(soup: BeautifulSoup, current_price: int) -> int:
    """
    [LUẬT 2] Giá gốc: <del> — nếu không có thì gán bằng current_price.
    """
    # [LUẬT 2] Tìm <del> trước tiên
    del_el = soup.find("del")
    if del_el:
        orig = to_int_price(del_el.get_text(strip=True))
        if orig > 0:
            return orig

    # Fallback: các selector giá gốc khác
    for sel in [".p-price .price-old del", ".price-old del",
                "span.price-old del", ".product-info del"]:
        el = soup.select_one(sel)
        if el:
            orig = to_int_price(el.get_text(strip=True))
            if orig > 0:
                return orig

    # [LUẬT 2] Không có giá gốc → gán bằng current_price
    return current_price


def parse_product_code(soup: BeautifulSoup) -> str:
    """
    SKU / Mã sản phẩm từ 3 nguồn theo độ ưu tiên:
    1. itemprop='sku' | itemprop='mpn'
    2. Regex 'Mã SP: ...' trong toàn text trang
    3. Selector class: .p-code, .product-code, ...
    """
    # Nguồn 1: itemprop
    for attr in ["sku", "mpn"]:
        el = soup.find(attrs={"itemprop": attr})
        if el:
            txt = clean_text(el.get("content") or el.get_text())
            if txt:
                return txt[:80]

    # Nguồn 2: regex trong toàn trang
    page_text = soup.get_text()
    m = re.search(
        r'(?:Mã\s*(?:sản\s*phẩm|SP)|SKU|Model\s*#|Mã\s*hàng)'
        r'[:\s#]*([A-Z0-9\-_]{3,50})',
        page_text, re.IGNORECASE
    )
    if m:
        return m.group(1).strip()

    # Nguồn 3: class selector
    for sel in [".p-code", ".product-code", ".sku",
                "[class*='product-code']", "[class*='pro-sku']",
                ".product-sku", "[class*='sku']"]:
        el = soup.select_one(sel)
        if el:
            txt = clean_text(el.get_text())
            if txt and len(txt) < 80:
                return txt

    return "N/A"


def parse_specs(soup: BeautifulSoup) -> dict:
    """
    Bóc bảng thông số kỹ thuật — 3 chiến lược:

    Chiến lược A — Bảng trong tab #tabs-1 (Hacom OpenCart chuẩn):
        <div id="tabs-1"> <table> ... </table> </div>
        Mỗi <tr> có 2 <td>: key, value
        <td colspan>2</td> → tiêu đề nhóm

    Chiến lược B — Bảng bất kỳ có đủ hàng (fallback):
        Bất kỳ <table> nào có ≥ 3 hàng

    Chiến lược C — .attribute-item hoặc li "Key: Value":
        <div class="attribute-item">
          <span class="att-name">Socket</span>
          <span class="att-text">LGA1700</span>
        </div>
    """
    specs: dict[str, str] = {}
    group = "Thông số kỹ thuật"

    # ── Chiến lược A: Tab thông số ────────────────────────────────────
    table = None
    for sel in ["#tabs-1", "#tab1", ".product-tab", ".box-product-info",
                ".product-specs", ".product-specifications",
                "[class*='spec']", "[id*='thong-so']"]:
        container = soup.select_one(sel)
        if container:
            tbl = container.select_one("table")
            if tbl:
                table = tbl
                break

    # ── Chiến lược B: Bảng bất kỳ ────────────────────────────────────
    if not table:
        for tbl in soup.find_all("table"):
            if len(tbl.find_all("tr")) >= 3:
                table = tbl
                break

    if table:
        for row in table.find_all("tr"):
            ths = row.find_all("th")
            tds = row.find_all("td")

            # Tiêu đề nhóm: th không có td
            if ths and not tds:
                txt = clean_text(ths[0].get_text())
                if txt and len(txt) < 80:
                    group = txt
                continue

            # Tiêu đề nhóm: td colspan > 1
            if len(tds) == 1:
                try:
                    if int(tds[0].get("colspan", 1)) > 1:
                        txt = clean_text(tds[0].get_text())
                        if txt and len(txt) < 80:
                            group = txt
                except (ValueError, TypeError):
                    pass
                continue

            # Hàng key-value: td[0]=key, td[1]=value
            if len(tds) >= 2:
                k = clean_text(tds[0].get_text())
                v = clean_text(tds[1].get_text())
                if k and 0 < len(k) < 120:
                    specs[f"{group} > {k}"] = v
                continue

            # th + td
            if len(ths) == 1 and len(tds) == 1:
                k = clean_text(ths[0].get_text())
                v = clean_text(tds[0].get_text())
                if k and 0 < len(k) < 120:
                    specs[f"{group} > {k}"] = v

    # ── Chiến lược C: .attribute-item ────────────────────────────────
    if not specs:
        for item in soup.select(".attribute-item, .list-attribute li, .product-attribute li"):
            k_el = item.select_one(".att-name, .attribute-name, dt, th")
            v_el = item.select_one(".att-text, .attribute-value, dd, td")
            if k_el and v_el:
                k = clean_text(k_el.get_text())
                v = clean_text(v_el.get_text())
                if k and 0 < len(k) < 120:
                    specs[f"{group} > {k}"] = v

    # ── Chiến lược C2: li "Key: Value" trong mô tả ────────────────────
    if not specs:
        for li in soup.select(".product-detail-info li, .short-desc li, .product-info li"):
            text = clean_text(li.get_text())
            if ":" in text and len(text) < 200:
                k, _, v = text.partition(":")
                k, v = k.strip(), v.strip()
                if k and 0 < len(k) < 100:
                    specs[k] = v

    # ── PC Build: Danh sách linh kiện ─────────────────────────────────
    if not specs:
        for sel in [".product-build li", ".build-config li",
                    "#js-summary li", ".box-build li", ".config-list li"]:
            items = soup.select(sel)
            if items:
                for item in items:
                    text = clean_text(item.get_text())
                    if not text:
                        continue
                    if ":" in text:
                        k, _, v = text.partition(":")
                        k, v = k.strip(), v.strip()
                        if k and v:
                            specs[k] = v
                    else:
                        specs[f"Linh kiện {len(specs)+1}"] = text
                if specs:
                    break

    return specs


# ═════════════════════════════════════════════════════════════════════════
# 🕷️  CÀO 1 URL
# ═════════════════════════════════════════════════════════════════════════
async def scrape_one(
    context: BrowserContext,
    url: str,
    sem: asyncio.Semaphore,
    job_category: str,
) -> dict:
    """
    Cào 1 trang sản phẩm Hacom.

    Luồng theo đúng luật bắt buộc:
        1. page.goto(wait_until="domcontentloaded", timeout=60000)  [LUẬT 1]
        2. wait_for_timeout(2500)  [LUẬT 1] — chờ Tailwind/JS render
        3. Lấy HTML → BeautifulSoup parse offline (nhanh, không thêm request)
        4. Parse: Tên → Giá [24px] → del → SKU → Category → Specs
        5. Tính discount_percent
        6. Đóng tab, trả về dict

    Luôn trả về dict (không bao giờ None/Exception ra ngoài)
    → URL luôn được ghi vào CSV → Smart Resume bỏ qua lần sau.
    """
    # Khung record mặc định
    record: dict = {
        "url"             : url,
        "product_name"    : "N/A",
        "current_price"   : 0,
        "original_price"  : 0,
        "discount_percent": 0,
        "product_code"    : "N/A",
        "category"        : job_category,
        "specifications"  : "{}",
        "updated_at"      : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    async with sem:
        page: Page = await context.new_page()

        # ── Chặn image / media / font → nhanh hơn ~40% ───────────────
        async def block_heavy(route):
            if route.request.resource_type in ("image", "media", "font", "stylesheet"):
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
            # ── [LUẬT 1] goto với domcontentloaded + 60s timeout ─────
            await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=PAGE_TIMEOUT,          # 60_000 ms
            )

            # ── [LUẬT 1] Chờ JS/Tailwind render xong (2500ms) ────────
            await page.wait_for_timeout(JS_RENDER_WAIT)   # 2_500 ms

            # ── Lấy toàn bộ HTML → parse bằng BeautifulSoup ──────────
            html = await page.content()
            soup = BeautifulSoup(html, "lxml")

            # ── Tên sản phẩm ─────────────────────────────────────────
            record["product_name"] = parse_name(soup)

            # ── [LUẬT 2] Giá hiện tại (text-[24px]) ──────────────────
            record["current_price"] = parse_current_price(soup)

            # ── [LUẬT 2] Giá gốc (<del>) — fallback = current_price ──
            record["original_price"] = parse_original_price(
                soup, record["current_price"]
            )

            # ── Tính % giảm giá ───────────────────────────────────────
            cur  = record["current_price"]
            orig = record["original_price"]
            if orig > cur > 0:
                record["discount_percent"] = round((orig - cur) / orig * 100, 1)

            # ── Mã sản phẩm ──────────────────────────────────────────
            record["product_code"] = parse_product_code(soup)

            # ── Category (suy luận từ URL + tên) ─────────────────────
            record["category"] = infer_category(record["product_name"], url)

            # ── Bảng thông số kỹ thuật ────────────────────────────────
            specs = parse_specs(soup)
            record["specifications"] = json.dumps(specs, ensure_ascii=False)

        except Exception:
            # Giữ nguyên record rỗng — URL vẫn ghi vào CSV
            pass
        finally:
            await page.close()

    record["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return record


# ═════════════════════════════════════════════════════════════════════════
# 🚀  CHẠY 1 JOB
# ═════════════════════════════════════════════════════════════════════════
async def run_job(job: dict, context: BrowserContext) -> dict:
    """Pipeline hoàn chỉnh cho 1 cặp (input_file → output_file)."""
    category    = job["category"]
    input_file  = job["input"]
    out_name    = job["out_test"] if TEST_MODE else job["out_full"]
    output_file = Path(OUTPUT_DIR) / out_name

    print(f"\n{'═'*65}")
    print(f"  📂 [{category}]  {input_file}  →  {out_name}")
    print(f"{'═'*65}")

    if not Path(input_file).exists():
        print(f"  ❌ Không tìm thấy: {input_file}")
        return {"category": category, "ok": 0, "no_price": 0, "error": 0}

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    try:
        pending = load_pending(input_file, str(output_file))
    except ValueError as e:
        print(f"  ❌ {e}")
        return {"category": category, "ok": 0, "no_price": 0, "error": 0}

    if not pending:
        print("  ✅ Đã cào xong file này — bỏ qua")
        return {"category": category, "ok": 0, "no_price": 0,
                "error": 0, "total": 0, "file": str(output_file)}

    if TEST_MODE:
        pending = pending[:TEST_LIMIT]
        print(f"  🛠️  TEST MODE: chỉ cào {len(pending)} URL đầu")

    writer = CsvWriter(str(output_file))
    stats  = {"ok": 0, "no_price": 0, "error": 0}
    total  = len(pending)

    print(f"\n  🕷️  Cào {total:,} sản phẩm  |  {MAX_TABS} tabs song song\n")

    sem   = asyncio.Semaphore(MAX_TABS)
    tasks = [scrape_one(context, url, sem, category) for url in pending]

    with atqdm(total=total, desc=f"  {category:<12}",
               unit="sp", ncols=88, colour="cyan") as pbar:

        for coro in asyncio.as_completed(tasks):
            record = await coro
            name   = record["product_name"]

            # Phân loại kết quả
            if name not in ("N/A", ""):
                key = "ok" if record["current_price"] > 0 else "no_price"
            else:
                key = "error"
            stats[key] += 1

            # Ghi real-time
            writer.append(record)

            # Checkpoint định kỳ
            total_done = sum(stats.values())
            if (not TEST_MODE
                    and CHECKPOINT_EVERY > 0
                    and total_done % CHECKPOINT_EVERY == 0):
                save_checkpoint(str(output_file), total_done)

            pbar.set_postfix({
                "✅": stats["ok"],
                "⚠️": stats["no_price"],
                "❌": stats["error"],
            }, refresh=True)
            pbar.update(1)

    # Checkpoint cuối job
    if not TEST_MODE and sum(stats.values()) > 0:
        save_checkpoint(str(output_file), sum(stats.values()))

    return {
        "category": category,
        "ok"      : stats["ok"],
        "no_price": stats["no_price"],
        "error"   : stats["error"],
        "total"   : total,
        "file"    : str(output_file),
    }


# ═════════════════════════════════════════════════════════════════════════
# 🏁  MAIN
# ═════════════════════════════════════════════════════════════════════════
async def main():
    mode = "🛠️  TEST MODE" if TEST_MODE else "🚀 FULL MODE"
    print("╔══════════════════════════════════════════════════════════════╗")
    print(f"║   HACOM DETAIL SCRAPER  v1.0  —  {mode:<27}║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print(f"\n  Stack      : async_playwright + BeautifulSoup + Pandas")
    print(f"  Anti-Crash : domcontentloaded + {JS_RENDER_WAIT}ms JS wait")
    print(f"  Tailwind   : text-[24px] price selector")
    print(f"  Output dir : {OUTPUT_DIR}")
    if TEST_MODE:
        print(f"  Test limit : {TEST_LIMIT} URL / file")

    # In tổng quan
    print()
    grand_total = 0
    for job in JOBS:
        if Path(job["input"]).exists():
            n = len(pd.read_csv(job["input"], encoding="utf-8-sig"))
            grand_total += n
            print(f"  📋 {job['input']:<28} {n:>5,} URLs  [{job['category']}]")
        else:
            print(f"  ❌ {job['input']} — không tìm thấy!")
    print(f"  {'─'*55}")
    print(f"     Tổng cộng: {grand_total:,} URLs\n")

    all_results = []
    grand_start = time.time()

    # 1 browser duy nhất cho cả 4 jobs (khởi động 1 lần)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="vi-VN",
            extra_http_headers={"Accept-Language": "vi-VN,vi;q=0.9"},
        )
        # Ẩn navigator.webdriver
        await context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )

        # Chạy lần lượt từng job
        for job in JOBS:
            t0     = time.time()
            result = await run_job(job, context)
            result["elapsed"] = time.time() - t0
            all_results.append(result)

        await browser.close()

    # ── Báo cáo tổng kết ─────────────────────────────────────────────
    grand_elapsed = time.time() - grand_start
    gh = int(grand_elapsed // 3600)
    gm = int((grand_elapsed % 3600) // 60)
    gs = int(grand_elapsed % 60)

    print("\n" + "═" * 68)
    print("  KẾT QUẢ TỔNG KẾT")
    print("═" * 68)
    print(f"  {'Danh mục':<14} {'✅ OK':>7} {'⚠️ Liên hệ':>11} "
          f"{'❌ Lỗi':>7} {'Tổng':>7} {'Thời gian':>10}")
    print(f"  {'─'*14} {'─'*7} {'─'*11} {'─'*7} {'─'*7} {'─'*10}")

    total_ok = total_np = total_err = 0
    for r in all_results:
        ok  = r.get("ok",       0)
        np_ = r.get("no_price", 0)
        err = r.get("error",    0)
        tot = r.get("total", ok + np_ + err)
        sec = r.get("elapsed",  0)
        m_, s_ = int(sec // 60), int(sec % 60)
        total_ok  += ok
        total_np  += np_
        total_err += err
        print(f"  {r['category']:<14} {ok:>7,} {np_:>11,} "
              f"{err:>7,} {tot:>7,} {m_:>7}:{s_:02d}")

    print(f"  {'─'*14} {'─'*7} {'─'*11} {'─'*7} {'─'*7} {'─'*10}")
    print(f"  {'TỔNG':<14} {total_ok:>7,} {total_np:>11,} "
          f"{total_err:>7,} {total_ok+total_np+total_err:>7,} "
          f"{gh:>4}:{gm:02d}:{gs:02d}")
    print("═" * 68)

    # File output
    print(f"\n  📁 File đầu ra:")
    dfs = []
    for r in all_results:
        if "file" in r:
            p = Path(r["file"])
            if p.exists():
                try:
                    df_tmp = pd.read_csv(p, encoding="utf-8-sig")
                    dfs.append(df_tmp)
                    size = p.stat().st_size / 1024
                    print(f"     {p.name:<38} {len(df_tmp):>5,} dòng "
                          f" ({size:.1f} KB)")
                except Exception:
                    print(f"     {p.name}")

    # Preview + category distribution
    if dfs:
        combined = pd.concat(dfs, ignore_index=True)
        print(f"\n  📊 Phân bổ category (tất cả file):")
        print(combined["category"].value_counts().to_string())
        if not combined.empty:
            print(f"\n  📋 Preview 3 dòng đầu:")
            print(combined[["product_name","current_price",
                             "discount_percent","category"]]
                  .head(3).to_string(index=False))

    if TEST_MODE:
        print(f"\n💡 Test OK? Đổi TEST_MODE = False rồi chạy lại để cào full.\n")
    else:
        # [LUẬT 3] Lưu file tổng hợp với try-except PermissionError
        combined_file = Path(OUTPUT_DIR) / "hacom_details.csv"
        try:
            if dfs:
                combined_out = pd.concat(dfs, ignore_index=True)
                combined_out.to_csv(
                    combined_file, index=False, encoding="utf-8-sig"
                )
                print(f"\n✅ File tổng hợp: {combined_file} "
                      f"({len(combined_out):,} dòng)")
        except PermissionError:
            print(f"\n⚠️  PermissionError: Hãy đóng file {combined_file} "
                  f"trong Excel rồi chạy lại.")
        except Exception as e:
            print(f"\n⚠️  Lỗi lưu file tổng hợp: {e}")

        print(f"\n✅ Hoàn tất! Dữ liệu tại: {OUTPUT_DIR}/\n")


# ─────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    asyncio.run(main())