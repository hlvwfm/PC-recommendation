"""
╔══════════════════════════════════════════════════════════════════════════╗
║   GEARVN SCRAPER  (Playwright Async)  v1.0                               ║
║   Shop   : GearVN.com                                                    ║
║   Output : url · product_name · current_price · product_code            ║
║            category · specifications (JSON) · updated_at                ║
║   Tính năng: Smart Resume · Real-time CSV · tqdm · Checkpoint            ║
╚══════════════════════════════════════════════════════════════════════════╝

Cài đặt:
    pip install playwright pandas tqdm
    python -m playwright install chromium

Chạy:
    python crawl_gv.py

Đầu vào : data/input/gearvn/urls_gv_laptop.csv   (cột 'url')
          → Đổi INPUT_FILE để cào nhóm khác
Đầu ra  : data/output/gearvn/gv_laptop_full.csv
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
INPUT_FILE  = "data/input/gearvn/urls_gv_monitor.csv"
OUTPUT_FILE = "data/output/gearvn/gv_monitor_full.csv"

# ┌──────────────────────────────────────────────────────────────────┐
# │  TEST_MODE = True   → cào 10 sp, lưu vào TEST_OUTPUT_FILE       │
# │  TEST_MODE = False  → cào toàn bộ, lưu vào OUTPUT_FILE          │
# └──────────────────────────────────────────────────────────────────┘
TEST_MODE        = False        # ← ĐỔI True / False TẠI ĐÂY
TEST_LIMIT       = 10
TEST_OUTPUT_FILE = "data/output/gearvn/gv_monitor_test_10.csv"

# ── Hiệu năng ────────────────────────────────────────────────────────────
MAX_CONCURRENT_TABS = 5        # Để 3 tránh GearVN chặn IP
PAGE_TIMEOUT        = 45_000   # ms — timeout page.goto()
ELEM_TIMEOUT        = 10_000   # ms — wait_for_selector (tăng lên 10s)
SPEC_TIMEOUT        = 6_000    # ms — timeout chờ bảng thông số

# ── Checkpoint ────────────────────────────────────────────────────────────
CHECKPOINT_EVERY = 100
CHECKPOINT_DIR   = "data/output/gearvn/checkpoints"

# ── Schema CSV ────────────────────────────────────────────────────────────
OUTPUT_COLS = [
    "url", "product_name", "current_price",
    "product_code", "category", "specifications", "updated_at",
]


# ─────────────────────────────────────────────────────────────────────────
# 🔒  THREAD-SAFE CSV WRITER
# ─────────────────────────────────────────────────────────────────────────
class CsvWriter:
    """Ghi từng dòng ngay lập tức. Thread-safe nhờ Lock."""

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
    """Trả về danh sách URL chưa cào (bỏ qua URL đã có trong output)."""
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
    """
    '2.590.000₫' → 2590000
    'Liên hệ' hoặc chuỗi không có số → 0
    """
    if not text:
        return 0
    # Nếu chứa "liên hệ" hoặc "contact" → giá = 0
    if re.search(r"liên\s*hệ|contact", text, re.IGNORECASE):
        return 0
    digits = re.sub(r"[^\d]", "", text)
    return int(digits) if digits else 0


def infer_category(name: str, url: str) -> str:
    """Suy luận category từ URL + tên sản phẩm."""
    text = (url + " " + name).lower()

    if any(k in text for k in ["laptop", "notebook", "macbook"]):
        if "gaming" in text or "game" in text:
            return "Laptop Gaming"
        if "macbook" in text:
            return "MacBook"
        return "Laptop"

    if any(k in text for k in ["man-hinh", "monitor", "màn hình"]):
        return "Monitor"

    if any(k in text for k in ["cpu", "bo-vi-xu-ly", "processor",
                                 "core-i", "core i", "ryzen", "vi xử lý"]):
        return "CPU"
    if any(k in text for k in ["vga", "card-man-hinh", "rtx", "gtx",
                                 "rx-", "arc-", "card màn hình"]):
        return "VGA"
    if re.search(r'\bram\b|ddr[45]', text):
        return "RAM"
    if any(k in text for k in ["ssd", "nvme", "o-cung-ssd"]):
        return "SSD"
    if any(k in text for k in ["hdd", "o-cung-hdd"]):
        return "HDD"
    if any(k in text for k in ["mainboard", "bo-mach", "motherboard"]):
        return "Mainboard"
    if any(k in text for k in ["nguon", "psu", "power-supply"]):
        return "PSU"
    if any(k in text for k in ["tan-nhiet", "cooler", "cooling", "tan nhiet"]):
        return "Cooling"
    if any(k in text for k in ["/case", "vo-may", "case-may"]):
        return "Case"

    return "Linh kiện khác"


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  BÓC TÁCH BẢNG THÔNG SỐ — ĐẶC THÙ GEARVN
#
#  GearVN có 2 cấu trúc bảng khác nhau tuỳ loại sản phẩm:
#
#  Loại A — CPU / Linh kiện (inline, inject qua script):
#      #gvn-specs-container-table
#      <tr class="gvn-spec-row"><th colspan="2">Tên nhóm</th></tr>  ← header
#      <tr class="gvn-spec-row"><th>Key</th><td>Value</td></tr>      ← data
#
#  Loại B — Màn hình / một số SP khác (trong modal popup):
#      #gvn-specs-container trống khi DOM load,
#      bảng đầy đủ chỉ xuất hiện sau khi click nút mở modal.
#      Cấu trúc trong modal:
#      <tr><th colspan="2">Thông số kỹ thuật</th></tr>  ← tiêu đề
#      <tr><th>Key</th><td>Value</td></tr>               ← data (không có class)
# ─────────────────────────────────────────────────────────────────────────

async def _parse_table_rows(
    rows: list, current_group: str = "Thông số kỹ thuật"
) -> dict[str, str]:
    """
    Hàm dùng chung: duyệt danh sách row Playwright,
    xử lý cả Loại A (có .gvn-spec-row) lẫn Loại B (plain tr).
    """
    specs: dict[str, str] = {}
    for row in rows:
        # Header nhóm: th có colspan (VD: "Điểm nổi bật", "Thông số kỹ thuật")
        header_el = row.locator("th[colspan]")
        if await header_el.count() > 0:
            txt = (await header_el.inner_text()).strip()
            if txt:
                current_group = txt
            continue

        # Hàng Key-Value
        th_el = row.locator("th:not([colspan])")
        td_el = row.locator("td")
        if await th_el.count() > 0 and await td_el.count() > 0:
            key = (await th_el.inner_text()).strip()
            val = (await td_el.inner_text()).strip()
            val = re.sub(r"\s{2,}", " ", val.replace("\n", " ")).strip()
            if key:
                specs[f"{current_group} > {key}"] = val

    return specs


async def extract_specs_inline(page: Page) -> dict[str, str]:
    """
    Loại A: Bóc từ #gvn-specs-container-table (CPU, RAM, SSD...).
    Script inject nội dung vào container ngay sau khi trang load.
    Chờ tối đa SPEC_TIMEOUT ms.
    """
    specs: dict[str, str] = {}
    try:
        await page.wait_for_selector(
            "#gvn-specs-container-table", timeout=SPEC_TIMEOUT
        )
        rows = await page.locator(
            "#gvn-specs-container-table tr"
        ).all()
        specs = await _parse_table_rows(rows)
    except Exception:
        pass
    return specs


async def extract_specs_modal(page: Page) -> dict[str, str]:
    """
    Loại B: Bóc từ modal popup — dùng cho Màn hình và SP không có inline table.

    Quy trình:
        1. Tìm + click nút mở modal thông số (nhiều tên khác nhau)
        2. Chờ modal/overlay xuất hiện và có bảng bên trong
        3. Bóc tách bảng plain (tr > th + td, không có class đặc biệt)
        4. Đóng modal (nếu cần)
    """
    specs: dict[str, str] = {}

    # ── Bước 1: Click nút mở modal ────────────────────────────────────
    btn_candidates = [
        "Xem thông số kỹ thuật",
        "Xem cấu hình chi tiết",
        "Thông số kỹ thuật",
        "Xem thông tin chi tiết",
        "Xem chi tiết",
    ]
    clicked = False
    for text in btn_candidates:
        try:
            btn = page.get_by_text(text, exact=False)
            if await btn.count() > 0 and await btn.first.is_visible():
                await btn.first.scroll_into_view_if_needed()
                await btn.first.click(force=True)
                clicked = True
                break
        except Exception:
            continue

    # JS fallback nếu Playwright không click được (bị overlay che)
    if not clicked:
        await page.evaluate("""() => {
            const keywords = [
                'Xem thông số kỹ thuật', 'Xem cấu hình chi tiết',
                'Thông số kỹ thuật', 'Xem thông tin chi tiết'
            ];
            const els = Array.from(document.querySelectorAll(
                'a, button, div[role="button"], span, p'
            ));
            const btn = els.find(el =>
                keywords.some(k => el.textContent.trim().includes(k))
            );
            if (btn) { btn.scrollIntoView(); btn.click(); }
        }""")
        await page.wait_for_timeout(600)

    # ── Bước 2: Chờ modal xuất hiện và có bảng ───────────────────────
    # GearVN modal thường là .modal-content, .popup-content hoặc
    # bất kỳ overlay nào chứa table với th + td
    modal_table_selectors = [
        ".modal-content table",
        ".modal-body table",
        ".popup-content table",
        ".modal table",
        "[class*='modal'] table",
        "[class*='popup'] table",
        "[class*='overlay'] table",
        # Selector rộng nhất: bất kỳ table nào xuất hiện sau click
        "table:has(th):has(td)",
    ]

    found_sel = None
    for sel in modal_table_selectors:
        try:
            await page.wait_for_selector(sel, timeout=3_000)
            # Kiểm tra table có thực sự chứa dữ liệu không
            row_count = await page.locator(f"{sel} tr").count()
            if row_count > 1:
                found_sel = sel
                break
        except Exception:
            continue

    if not found_sel:
        return specs

    # ── Bước 3: Bóc tách bảng trong modal ────────────────────────────
    try:
        rows = await page.locator(f"{found_sel} tr").all()
        specs = await _parse_table_rows(rows)
    except Exception:
        pass

    # ── Bước 4: Đóng modal (click backdrop hoặc nút X) ───────────────
    try:
        close_btn = page.locator(
            ".modal .close, .modal-header .close, "
            "[class*='close'], [aria-label='Close'], "
            "[class*='btn-close']"
        ).first
        if await close_btn.count() > 0:
            await close_btn.click(force=True)
    except Exception:
        # Nhấn Escape để đóng modal nếu không tìm thấy nút X
        try:
            await page.keyboard.press("Escape")
        except Exception:
            pass

    return specs


async def extract_specs_gearvn(page: Page) -> dict[str, str]:
    """
    Entry point tổng hợp — tự động chọn chiến lược phù hợp:

        Bước 1: Thử Loại A (inline table — CPU, RAM, SSD...)
        Bước 2: Nếu rỗng → thử Loại B (modal popup — Monitor, Laptop...)
        Bước 3: Nếu vẫn rỗng → fallback product-desc-short
    """
    # ── Loại A: Inline table ──────────────────────────────────────────
    specs = await extract_specs_inline(page)
    if specs:
        return specs

    # ── Loại B: Modal popup ───────────────────────────────────────────
    # Cuộn thêm để đảm bảo nút "Xem thông số" vào viewport
    await page.evaluate(
        "window.scrollTo({top: document.body.scrollHeight * 0.6, behavior: 'smooth'})"
    )
    await page.wait_for_timeout(500)

    specs = await extract_specs_modal(page)
    return specs


async def extract_specs_fallback(page: Page) -> dict[str, str]:
    """
    Fallback cuối: Bóc từ .product-desc-short khi cả 2 loại trên thất bại.
    Màn hình GearVN thường có product-desc-short rỗng → trả về {} là bình thường.
    """
    specs: dict[str, str] = {}
    try:
        items = await page.locator(".product-desc-short li").all()
        for item in items:
            text = (await item.inner_text()).strip()
            if not text:
                continue
            if ":" in text:
                parts = text.split(":", 1)
                k = parts[0].strip().lstrip("⭐ ").strip()
                v = parts[1].strip()
                if k and len(k) < 80:
                    specs[k] = v
            else:
                clean = text.lstrip("⭐ ").strip()
                if clean and len(clean) < 100:
                    specs[f"Ghi chú {len(specs)+1}"] = clean
    except Exception:
        pass
    return specs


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

        # ── Chặn tài nguyên nặng để tiết kiệm RAM ────────────────────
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
            # GearVN: .product-name h1  (đảm bảo trang load xong)
            # ════════════════════════════════════════════════════════
            try:
                # Chờ đúng selector GearVN trước khi bóc
                await page.wait_for_selector(
                    ".product-name h1", timeout=ELEM_TIMEOUT
                )
                result["product_name"] = (
                    await page.locator(".product-name h1").first.inner_text()
                ).strip()
            except Exception:
                # Fallback: h1 bất kỳ hoặc og:title
                try:
                    result["product_name"] = (
                        await page.locator("h1").first.inner_text()
                    ).strip()
                except Exception:
                    try:
                        og = await page.get_attribute(
                            'meta[property="og:title"]', "content"
                        )
                        result["product_name"] = (og or "N/A").strip()
                    except Exception:
                        pass

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 2: GIÁ HIỆN TẠI
            # GearVN: .pro-price.a  (class "a" là giá sale)
            # Nếu "Liên hệ" → 0
            # ════════════════════════════════════════════════════════
            price_selectors = [
                ".pro-price.a",            # Giá sale chính (từ HTML mẫu)
                ".pro-price",              # Fallback nếu không có class .a
                "[class*='pro-price']",
                ".product-price .price",
                ".special-price",
            ]
            for sel in price_selectors:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = await el.inner_text()
                        price = clean_price(txt)
                        # Gán dù price = 0 (trường hợp "Liên hệ")
                        result["current_price"] = price
                        break
                except Exception:
                    continue

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 3: MÃ SẢN PHẨM (SKU)
            # GearVN: #pro_sku strong  → VD: "CPU-AMD-RYZ-5-5500"
            # ════════════════════════════════════════════════════════
            sku_selectors = [
                "#pro_sku strong",          # Selector chính từ HTML GearVN
                "#pro_sku",
                ".product-sku strong",
                "[id*='sku'] strong",
                "[class*='product-sku']",
            ]
            for sel in sku_selectors:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = (await el.inner_text()).strip()
                        # Bóc phần sau dấu ':' nếu có "Mã sản phẩm: XXX"
                        m = re.search(
                            r'(?:Mã\s*sản\s*phẩm|SKU|Code)[:\s]*(.+)',
                            txt, re.IGNORECASE
                        )
                        result["product_code"] = (
                            m.group(1).strip() if m else txt[:80]
                        )
                        if result["product_code"]:
                            break
                except Exception:
                    continue

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 4: CATEGORY — Tự suy luận từ URL + Tên
            # ════════════════════════════════════════════════════════
            result["category"] = infer_category(result["product_name"], url)

            # ════════════════════════════════════════════════════════
            # TRƯỜNG 5: BẢNG THÔNG SỐ KỸ THUẬT
            # GearVN inject qua script → #gvn-specs-container-table
            # Cần chờ script thực thi xong
            # ════════════════════════════════════════════════════════

            # Cuộn xuống để script lazy-load thực thi
            await page.evaluate(
                "window.scrollTo({top: document.body.scrollHeight * 0.5, behavior: 'smooth'})"
            )
            await page.wait_for_timeout(800)

            specs = await extract_specs_gearvn(page)

            # Nếu bảng chính không có → dùng product-desc-short
            if not specs:
                specs = await extract_specs_fallback(page)

            result["specifications"] = json.dumps(specs, ensure_ascii=False)

            # ════════════════════════════════════════════════════════
            # CẬP NHẬT updated_at theo thời điểm thực tế hoàn thành
            # ════════════════════════════════════════════════════════
            result["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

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
    print("║   GEARVN SCRAPER  v1.0  —  BẮT ĐẦU                      ║")
    print("╚══════════════════════════════════════════════════════════╝")

    # ── Tạo thư mục nếu chưa có ───────────────────────────────────────
    Path("data/input/gearvn").mkdir(parents=True, exist_ok=True)
    Path("data/output/gearvn").mkdir(parents=True, exist_ok=True)

    print(f"\n📂 Input : {INPUT_FILE}")
    print(f"📁 Output: {OUTPUT_FILE}")

    # ── Đọc + Smart Resume ────────────────────────────────────────────
    try:
        pending_urls = load_pending_urls(INPUT_FILE, OUTPUT_FILE)
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ {e}"); return

    if not pending_urls:
        print("✅ Tất cả URL đã được cào. Không có gì cần làm."); return

    # ── Chọn chế độ ───────────────────────────────────────────────────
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

    # ── Playwright ────────────────────────────────────────────────────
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
        # Ẩn dấu hiệu automation
        await context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )

        sem   = asyncio.Semaphore(MAX_CONCURRENT_TABS)
        tasks = [scrape_one(context, url, sem) for url in pending_urls]

        # ── Progress bar realtime ──────────────────────────────────────
        with atqdm(total=len(pending_urls), desc="GearVN",
                   unit="sp", ncols=90, colour="red") as pbar:
            for coro in asyncio.as_completed(tasks):
                result = await coro

                name = result["product_name"]
                if name not in ("N/A", ""):
                    stats["ok" if result["current_price"] > 0 else "no_price"] += 1
                else:
                    stats["error"] += 1

                writer.append(result)

                # Checkpoint định kỳ (chỉ ở full mode)
                total_done = sum(stats.values())
                if (not TEST_MODE and CHECKPOINT_EVERY > 0
                        and total_done % CHECKPOINT_EVERY == 0):
                    threading.Thread(
                        target=save_checkpoint,
                        args=(active_output, total_done),
                        daemon=True,
                    ).start()

                pbar.set_postfix({
                    "✅": stats["ok"],
                    "⚠": stats["no_price"],
                    "❌": stats["error"],
                }, refresh=True)
                pbar.update(1)

        await browser.close()

    # ── Báo cáo ───────────────────────────────────────────────────────
    elapsed = time.time() - start
    h = int(elapsed // 3600)
    m = int((elapsed % 3600) // 60)
    s = int(elapsed % 60)
    rate = sum(stats.values()) / elapsed * 60 if elapsed > 0 else 0

    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║              KẾT QUẢ — GEARVN SCRAPER                   ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  ✅ Đủ dữ liệu (tên + giá)  : {stats['ok']:>6,}                  ║")
    print(f"║  ⚠️  Có tên, giá = 0 (L/H)   : {stats['no_price']:>6,}                  ║")
    print(f"║  ❌ Không lấy được gì        : {stats['error']:>6,}                  ║")
    print(f"║  ⏱️  Thời gian               : {h:02d}:{m:02d}:{s:02d}               ║")
    print(f"║  🚀 Tốc độ                  : {rate:>6.1f} sp/phút           ║")
    print(f"║  📁 {active_output:<50}║")
    print("╚══════════════════════════════════════════════════════════╝")

    # Preview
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


# ─────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    asyncio.run(main())