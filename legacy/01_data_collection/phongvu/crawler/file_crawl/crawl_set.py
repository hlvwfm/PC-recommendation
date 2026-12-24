"""
╔══════════════════════════════════════════════════════════════════════════╗
║   PHONG VŨ — SCRAPER MÁY TÍNH BỘ / SET  (Playwright Async)  v2.0        ║
║   Tính năng: Bóc tách Tên · Giá · SKU · Brand · Thông số · Tồn kho     ║
║              Smart Resume · Real-time CSV · Thanh tiến trình tqdm        ║
╚══════════════════════════════════════════════════════════════════════════╝

Cài đặt:
    pip install playwright pandas tqdm
    python -m playwright install chromium

Chạy:
    python crawl_set.py

Đầu vào : may_tinh_de_ban_urls.csv  (cột 'url')
Đầu ra  : may_tinh_bo_full_data.csv (tự động resume nếu đã có)
"""

import asyncio
import csv
import json
import os
import re
import threading
import time
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright, Page, BrowserContext
from tqdm.asyncio import tqdm as atqdm

# ─────────────────────────────────────────────────────────────────────────
# ⚙️  CẤU HÌNH — CHỈ SỬA PHẦN NÀY
# ─────────────────────────────────────────────────────────────────────────
INPUT_FILE  = "may_tinh_de_ban_urls.csv"
OUTPUT_FILE = "may_tinh_bo_full_data.csv"

MAX_TABS       = 10
PAGE_TIMEOUT   = 45_000
ELEM_TIMEOUT   = 8_000
CLICK_WAIT_MS  = 1_500
SCROLL_WAIT_MS = 800

# ┌───────────────────────────────────────────────────────────────────┐
# │  ĐỔI DÒNG NÀY ĐỂ CHUYỂN GIỮA TEST VÀ FULL                        │
# │  TEST_MODE = True   → cào 5 URL, lưu vào may_tinh_bo_test_5.csv  │
# │  TEST_MODE = False  → cào toàn bộ, lưu vào OUTPUT_FILE           │
# └───────────────────────────────────────────────────────────────────┘
TEST_MODE        = False       # ← ĐỔI True / False TẠI ĐÂY
TEST_LIMIT       = 5
TEST_OUTPUT_FILE = "may_tinh_bo_test_5.csv"

CHECKPOINT_EVERY = 50
CHECKPOINT_DIR   = "checkpoints_may_tinh_bo"

OUTPUT_COLS = [
    "url", "product_name", "current_price", "original_price",
    "discount_percent", "sku", "brand", "category",
    "stock_status", "specifications", "scraped_at",
]

# ─────────────────────────────────────────────────────────────────────────
# 🔒  THREAD-SAFE CSV WRITER
# ─────────────────────────────────────────────────────────────────────────
class CsvWriter:
    def __init__(self, path: str, columns: list[str]):
        self._path = path
        self._cols = columns
        self._lock = threading.Lock()
        if not Path(path).exists() or Path(path).stat().st_size == 0:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
                w.writeheader()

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
_checkpoint_lock = threading.Lock()

def save_checkpoint(output_file: str, count: int) -> None:
    with _checkpoint_lock:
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
    df = pd.read_csv(input_file)
    if "url" not in df.columns:
        raise ValueError(f"File '{input_file}' phải có cột 'url'")
    all_urls = df["url"].dropna().str.strip().unique().tolist()

    done: set[str] = set()
    if Path(output_file).exists() and Path(output_file).stat().st_size > 0:
        try:
            df_done = pd.read_csv(output_file, encoding="utf-8-sig", usecols=["url"])
            done = set(df_done["url"].dropna().str.strip().tolist())
        except Exception:
            pass

    pending = [u for u in all_urls if u not in done]
    skipped = len(all_urls) - len(pending)
    print(f"  📋 Tổng URL     : {len(all_urls):,}")
    print(f"  ✅ Đã cào xong  : {skipped:,}  (sẽ bỏ qua)")
    print(f"  🔄 Cần cào      : {len(pending):,}")
    return pending

# ─────────────────────────────────────────────────────────────────────────
# 🧹  TIỆN ÍCH
# ─────────────────────────────────────────────────────────────────────────
def clean_price(text: str) -> int:
    digits = re.sub(r"[^\d]", "", text)
    return int(digits) if digits else 0

def infer_brand(name: str) -> str:
    """
    Máy tính bộ / set thường mang thương hiệu của shop lắp ráp
    hoặc các hãng OEM lớn. Danh sách mở rộng cho phù hợp.
    """
    brands = [
        # Hãng máy bộ thương mại
        "Dell", "HP", "Lenovo", "ASUS", "Acer", "Apple",
        # Hãng lắp ráp Việt
        "Phong Vũ", "GearVN", "HACOM",
        # CPU (dùng để suy ra nếu tên chứa CPU)
        "Intel", "AMD",
        # Linh kiện tích hợp
        "NVIDIA", "MSI", "Gigabyte",
    ]
    name_up = name.upper()
    for b in brands:
        if b.upper() in name_up:
            return b
    return "N/A"

def infer_category(name: str, url: str) -> str:
    """Máy tính bộ → phân nhóm theo mục đích sử dụng."""
    text = (name + " " + url).lower()
    if any(k in text for k in ["gaming", "game", "rtx", "gtx", "rx 6", "rx 7"]):
        return "PC Gaming"
    if any(k in text for k in ["văn phòng", "office", "core i3", "core i5", "ryzen 5"]):
        return "PC Văn Phòng"
    if any(k in text for k in ["workstation", "đồ họa", "core i9", "ryzen 9", "threadripper"]):
        return "PC Workstation"
    if any(k in text for k in ["mini", "nuc", "htpc"]):
        return "Mini PC"
    if any(k in text for k in ["all-in-one", "aio", "imac"]):
        return "All-in-One"
    return "Máy Tính Bộ"   # Mặc định

# ─────────────────────────────────────────────────────────────────────────
# 🕷️  SCRAPER CHÍNH
# ─────────────────────────────────────────────────────────────────────────
async def scrape_one(context: BrowserContext, url: str, sem: asyncio.Semaphore) -> dict:
    result = {col: "N/A" for col in OUTPUT_COLS}
    result.update({
        "url": url, "current_price": 0, "original_price": 0,
        "discount_percent": 0, "specifications": "{}",
        "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })

    async with sem:
        page: Page = await context.new_page()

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
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
        })

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT)

            # ── Tên ──────────────────────────────────────────────────────
            try:
                await page.wait_for_selector("h1", timeout=ELEM_TIMEOUT)
                result["product_name"] = (await page.locator("h1").first.inner_text()).strip()
            except Exception:
                try:
                    og = await page.get_attribute('meta[property="og:title"]', "content")
                    result["product_name"] = (og or "N/A").strip()
                except Exception:
                    pass

            # ── Giá hiện tại ──────────────────────────────────────────────
            for sel in [
                ".att-product-detail-latest-price",
                "[class*='latest-price']",
                "[class*='current-price']",
                "[class*='sell-price']",
                ".css-8atqhb",
            ]:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        price = clean_price(await el.inner_text())
                        if price > 0:
                            result["current_price"] = price
                            break
                except Exception:
                    continue

            # ── Giá gốc ───────────────────────────────────────────────────
            for sel in [
                ".att-product-detail-original-price",
                "[class*='original-price']",
                "[class*='normal-price']",
                "del",
            ]:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        orig = clean_price(await el.inner_text())
                        if orig > 0:
                            result["original_price"] = orig
                            break
                except Exception:
                    continue

            # ── % giảm ────────────────────────────────────────────────────
            cur, orig = result["current_price"], result["original_price"]
            if orig > 0 and cur > 0 and orig > cur:
                result["discount_percent"] = round((orig - cur) / orig * 100, 1)

            # ── SKU ───────────────────────────────────────────────────────
            for sel in [".css-1f5a6jh", "[class*='sku']", "[class*='model']"]:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = await el.inner_text()
                        m = re.search(r'(?:SKU|Mã SP|Model)[:\s#]*([A-Z0-9\-]+)', txt, re.IGNORECASE)
                        result["sku"] = m.group(1).strip() if m else txt.strip()[:50]
                        break
                except Exception:
                    continue

            # ── Brand + Category ──────────────────────────────────────────
            result["brand"]    = infer_brand(result["product_name"])
            result["category"] = infer_category(result["product_name"], url)

            # ── Tồn kho ───────────────────────────────────────────────────
            for sel in [
                ".att-product-detail-stock-status",
                "[class*='stock-status']",
                "[class*='availability']",
            ]:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = (await el.inner_text()).lower()
                        if any(k in txt for k in ["còn hàng", "in stock"]):
                            result["stock_status"] = "Còn hàng"
                        elif any(k in txt for k in ["hết hàng", "out of stock"]):
                            result["stock_status"] = "Hết hàng"
                        else:
                            result["stock_status"] = txt.strip()[:30]
                        break
                except Exception:
                    continue

            if result["stock_status"] == "N/A":
                result["stock_status"] = "Còn hàng" if result["current_price"] > 0 else "N/A"

            # ── Bảng thông số ─────────────────────────────────────────────
            # Máy tính bộ hay có nhiều thông số hơn → chờ lâu hơn 1 chút
            specs_dict: dict[str, str] = {}

            try:
                await page.wait_for_load_state("networkidle", timeout=12_000)
            except Exception:
                pass

            for text in [
                "Xem thông tin chi tiết", "Xem cấu hình chi tiết",
                "Xem thêm nội dung", "Xem thêm", "Chi tiết sản phẩm",
            ]:
                try:
                    btn = page.get_by_text(text, exact=False)
                    if await btn.count() > 0 and await btn.first.is_visible():
                        await btn.first.scroll_into_view_if_needed()
                        await btn.first.click(force=True)
                        await page.wait_for_timeout(CLICK_WAIT_MS)
                        break
                except Exception:
                    continue

            spec_container = None
            for sel in [".css-50fq5o", "[class*='specification']", ".product-specifications"]:
                try:
                    await page.wait_for_selector(sel, timeout=ELEM_TIMEOUT)
                    spec_container = sel
                    break
                except Exception:
                    continue

            if spec_container:
                current_group = "Thông tin chung"
                try:
                    children = await page.locator(f"{spec_container} > *").all()
                    for child in children:
                        cls = await child.get_attribute("class") or ""

                        if "css-1geo7k4" in cls or "spec-group" in cls:
                            current_group = (await child.inner_text()).strip()

                        elif "css-19vrbri" in cls or "spec-row" in cls:
                            cols = await child.locator(".css-1lchwqw").all()
                            if len(cols) >= 2:
                                key = (await cols[0].inner_text()).strip()
                                val = (await cols[1].inner_text()).strip()
                            else:
                                divs = await child.locator("div").all()
                                key = (await divs[0].inner_text()).strip() if divs else ""
                                val = (await divs[1].inner_text()).strip() if len(divs) > 1 else ""
                            if key:
                                specs_dict[f"{current_group} > {key}"] = val
                except Exception:
                    pass

            # Fallback flex
            if not specs_dict:
                try:
                    rows = await page.locator(".css-19vrbri").all()
                    for row in rows:
                        k_el = row.locator('div[style*="flex: 2"]')
                        v_el = row.locator('div[style*="flex: 3"]')
                        if await k_el.count() > 0 and await v_el.count() > 0:
                            k = (await k_el.inner_text()).strip()
                            v = (await v_el.inner_text()).strip()
                            if k:
                                specs_dict[k] = v
                except Exception:
                    pass

            result["specifications"] = json.dumps(specs_dict, ensure_ascii=False)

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
    print("║   PHONG VŨ — SCRAPER MÁY TÍNH BỘ  v2.0  —  BẮT ĐẦU     ║")
    print("╚══════════════════════════════════════════════════════════╝")

    if not Path(INPUT_FILE).exists():
        print(f"❌ Không tìm thấy: {INPUT_FILE}")
        return

    print(f"\n📂 Đọc URL từ: {INPUT_FILE}")
    try:
        pending_urls = load_pending_urls(INPUT_FILE, OUTPUT_FILE)
    except ValueError as e:
        print(f"❌ {e}"); return

    if not pending_urls:
        print("✅ Tất cả URL đã cào xong."); return

    if TEST_MODE:
        pending_urls  = pending_urls[:TEST_LIMIT]
        active_output = TEST_OUTPUT_FILE
        print(f"\n🛠️  TEST MODE: Cào {len(pending_urls)} URL → {TEST_OUTPUT_FILE}")
    else:
        active_output = OUTPUT_FILE
        print(f"\n🚀 FULL MODE: Cào {len(pending_urls):,} URL → {OUTPUT_FILE}")

    writer = CsvWriter(active_output, OUTPUT_COLS)
    stats  = {"ok": 0, "empty": 0, "error": 0}
    start  = time.time()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage",
                  "--disable-gpu", "--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            locale="vi-VN",
            extra_http_headers={"Accept-Language": "vi-VN,vi;q=0.9"},
        )
        await context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )

        sem   = asyncio.Semaphore(MAX_TABS)
        tasks = [scrape_one(context, url, sem) for url in pending_urls]

        with atqdm(total=len(pending_urls), desc="Máy Tính Bộ", unit="sp",
                   ncols=90, colour="yellow") as pbar:
            for coro in asyncio.as_completed(tasks):
                result = await coro
                if result["product_name"] not in ("N/A", ""):
                    stats["ok" if result["current_price"] > 0 else "empty"] += 1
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

                pbar.set_postfix({"✅": stats["ok"], "⚠": stats["empty"],
                                  "❌": stats["error"]}, refresh=True)
                pbar.update(1)

        await browser.close()

    elapsed = time.time() - start
    h, m, s = int(elapsed // 3600), int((elapsed % 3600) // 60), int(elapsed % 60)
    rate = sum(stats.values()) / elapsed * 60 if elapsed > 0 else 0

    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║          KẾT QUẢ — MÁY TÍNH BỘ SCRAPER                  ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  ✅ Đủ dữ liệu          : {stats['ok']:>6,}                      ║")
    print(f"║  ⚠️  Có tên, thiếu giá  : {stats['empty']:>6,}                      ║")
    print(f"║  ❌ Lỗi / bỏ qua        : {stats['error']:>6,}                      ║")
    print(f"║  ⏱️  Thời gian           : {h:02d}:{m:02d}:{s:02d}                   ║")
    print(f"║  🚀 Tốc độ              : {rate:>6.1f} sp/phút               ║")
    print(f"║  📁 File: {active_output:<45}║")
    print("╚══════════════════════════════════════════════════════════╝")

    if Path(active_output).exists():
        df_p = pd.read_csv(active_output, encoding="utf-8-sig")
        if not df_p.empty:
            print("\n📋 PREVIEW 5 DÒNG ĐẦU:")
            print(df_p[["product_name", "brand", "category",
                         "current_price", "stock_status"]].head(5).to_string(index=False))

    if TEST_MODE:
        print(f"\n💡 Test OK? Đổi TEST_MODE = False rồi chạy lại để cào full.")
    else:
        print(f"\n💡 Dữ liệu đầy đủ tại: {OUTPUT_FILE}")


if __name__ == "__main__":
    asyncio.run(main())