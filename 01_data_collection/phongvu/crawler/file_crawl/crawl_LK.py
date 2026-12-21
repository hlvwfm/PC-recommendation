"""
╔══════════════════════════════════════════════════════════════════════════╗
║   PHONG VŨ — RE-SCRAPER THÔNG SỐ KỸ THUẬT  (Playwright Async)           ║
║                                                                          ║
║   Mục đích : Cào lại cột 'specifications' cho các dòng đang rỗng {}     ║
║   Input    : D:\\DACSM\\02_data_processing\\phongvu\\*.csv                 ║
║   Output   : Ghi đè file gốc (có backup trước)                          ║
║                                                                          ║
║   Luồng xử lý mỗi URL:                                                   ║
║     1. Mở trang → đóng popup voucher (click nút X)                      ║
║     2. Cuộn xuống để lazy-load nội dung                                  ║
║     3. Click "Xem thông tin chi tiết"                                    ║
║     4. Click "Xem thêm nội dung" (bung hết bảng)                        ║
║     5. Bóc bảng .css-9s7q9u                                              ║
╚══════════════════════════════════════════════════════════════════════════╝

Cài đặt:
    pip install playwright pandas tqdm
    python -m playwright install chromium

Chạy:
    python rescrape_phongvu_specs.py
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
# ⚙️  CẤU HÌNH
# ─────────────────────────────────────────────────────────────────────────

# Thư mục chứa các file CSV của Phong Vũ
INPUT_DIR   = r"D:\DACSM\02_data_processing\phongvu"

# Thư mục backup (tạo tự động trước khi ghi đè)
BACKUP_DIR  = r"D:\DACSM\02_data_processing\phongvu\_backup"

# ┌──────────────────────────────────────────────────────────────────┐
# │  TEST_MODE = True   → chỉ xử lý 5 URL đầu tiên mỗi file        │
# │  TEST_MODE = False  → xử lý toàn bộ URL có specs rỗng           │
# └──────────────────────────────────────────────────────────────────┘
TEST_MODE  = False     # ← ĐỔI True / False TẠI ĐÂY
TEST_LIMIT = 5

MAX_TABS      = 4      # Tab mở đồng thời (giảm nếu bị block)
PAGE_TIMEOUT  = 45_000
WAIT_AFTER_LOAD = 2_500  # ms chờ sau domcontentloaded
SCROLL_PAUSE    = 1_000  # ms dừng giữa các bước cuộn
CLICK_WAIT      = 1_500  # ms chờ sau mỗi lần click

# Selector bảng thông số Phong Vũ
SPEC_CONTAINER  = ".css-9s7q9u"
GROUP_HEADER    = ".css-1geo7k4"
SPEC_ROW        = ".css-19vrbri"
SPEC_COL        = ".css-1lchwqw"


# ─────────────────────────────────────────────────────────────────────────
# 🔒  THREAD-SAFE COUNTER
# ─────────────────────────────────────────────────────────────────────────
class Counter:
    def __init__(self):
        self._v = 0
        self._lock = threading.Lock()

    def inc(self):
        with self._lock:
            self._v += 1
            return self._v

    @property
    def value(self):
        return self._v


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  BÓC TÁCH BẢNG THÔNG SỐ PHONG VŨ
# ─────────────────────────────────────────────────────────────────────────
async def extract_specs_phongvu(page: Page) -> dict[str, str]:
    """
    Bóc bảng thông số từ container .css-9s7q9u.

    Cấu trúc:
        .css-1geo7k4  → Tên nhóm (VD: "Thông tin chung", "Cấu hình chi tiết")
        .css-19vrbri  → Hàng dữ liệu
            .css-1lchwqw[0] → Key
            .css-1lchwqw[1] → Value
    """
    specs: dict[str, str] = {}
    current_group = "Thông tin chung"

    try:
        # Chờ container xuất hiện
        await page.wait_for_selector(SPEC_CONTAINER, timeout=8_000)
        children = await page.locator(f"{SPEC_CONTAINER} > *").all()

        for child in children:
            cls = await child.get_attribute("class") or ""

            # Tiêu đề nhóm
            if "css-1geo7k4" in cls:
                txt = (await child.inner_text()).strip()
                if txt:
                    current_group = txt

            # Hàng Key-Value
            elif "css-19vrbri" in cls:
                cols = await child.locator(SPEC_COL).all()
                if len(cols) >= 2:
                    key = (await cols[0].inner_text()).strip()
                    val = (await cols[1].inner_text()).strip()
                    # Làm sạch khoảng trắng thừa và ký tự xuống dòng
                    val = re.sub(r"\s{2,}", " ", val.replace("\n", " ")).strip()
                    if key:
                        specs[f"{current_group} > {key}"] = val
    except Exception:
        pass

    return specs


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  SCRAPER CHÍNH — Cào specs của 1 URL
# ─────────────────────────────────────────────────────────────────────────
async def scrape_specs(context: BrowserContext, url: str,
                       sem: asyncio.Semaphore) -> dict[str, str]:
    """
    Trả về dict specs (có thể rỗng {} nếu thất bại).

    Luồng:
        1. Tải trang (domcontentloaded + wait 2.5s)
        2. Đóng popup voucher (nút X)
        3. Cuộn xuống từng đoạn → cuộn lên
        4. Click "Xem thông tin chi tiết"
        5. Click "Xem thêm nội dung"
        6. Bóc bảng .css-9s7q9u
    """
    async with sem:
        page: Page = await context.new_page()

        # Chặn ảnh/media/font để nhanh hơn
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

        specs: dict[str, str] = {}

        try:
            # ── BƯỚC 1: Tải trang ────────────────────────────────────
            await page.goto(url, wait_until="domcontentloaded",
                            timeout=PAGE_TIMEOUT)
            await page.wait_for_timeout(WAIT_AFTER_LOAD)

            # ── BƯỚC 2: Đóng popup voucher ───────────────────────────
            # Popup xuất hiện ngay khi vào trang — cần đóng trước khi làm gì
            popup_closed = False
            close_selectors = [
                # Nút X dạng SVG trong div .css-wf4tfl
                ".css-wf4tfl .css-5h8scr span",
                "[class*='css-wf4tfl'] [class*='css-5h8scr']",
                # Fallback: aria-label close
                "[aria-label='Close'], [aria-label='close']",
                "button[class*='close']",
            ]
            for sel in close_selectors:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0 and await el.is_visible():
                        await el.click(force=True)
                        await page.wait_for_timeout(800)
                        popup_closed = True
                        break
                except Exception:
                    continue

            # Fallback: nhấn Escape để tắt popup
            if not popup_closed:
                try:
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(500)
                except Exception:
                    pass

            # ── BƯỚC 3: Cuộn xuống để load lazy content ──────────────
            # Cuộn từng đoạn nhỏ để trigger intersection observer
            for fraction in [0.3, 0.5, 0.7, 1.0]:
                await page.evaluate(
                    f"window.scrollTo({{top: document.body.scrollHeight * {fraction},"
                    f" behavior: 'smooth'}})"
                )
                await page.wait_for_timeout(SCROLL_PAUSE)

            # Cuộn lên lại để thấy nút "Xem thông tin chi tiết"
            await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
            await page.wait_for_timeout(800)

            # ── BƯỚC 4: Click "Xem thông tin chi tiết" ───────────────
            detail_btn_texts = [
                "Xem thông tin chi tiết",
                "Xem cấu hình chi tiết",
                "Thông tin chi tiết",
            ]
            detail_clicked = False
            for text in detail_btn_texts:
                try:
                    # Dùng selector CSS chính xác từ HTML mẫu
                    btn = page.locator("div.button-text.css-1c7714w",
                                       has_text=text).first
                    if await btn.count() == 0:
                        btn = page.get_by_text(text, exact=False).first

                    if await btn.is_visible():
                        await btn.scroll_into_view_if_needed()
                        await btn.click(force=True)
                        await page.wait_for_timeout(CLICK_WAIT)
                        detail_clicked = True
                        break
                except Exception:
                    continue

            if not detail_clicked:
                # JS fallback
                await page.evaluate("""() => {
                    const keywords = ['Xem thông tin chi tiết',
                                      'Xem cấu hình chi tiết'];
                    const els = Array.from(document.querySelectorAll(
                        'div, button, span, a'
                    ));
                    const btn = els.find(el =>
                        keywords.some(k => el.textContent.trim().includes(k))
                        && !el.children.length
                    );
                    if (btn) { btn.scrollIntoView(); btn.click(); }
                }""")
                await page.wait_for_timeout(CLICK_WAIT)

            # ── BƯỚC 5: Click "Xem thêm nội dung" ────────────────────
            # Nút này bung hết toàn bộ bảng specs
            more_btn_texts = [
                "Xem thêm nội dung",
                "Xem thêm",
                "Xem tất cả",
            ]
            for text in more_btn_texts:
                try:
                    # Selector chính từ HTML mẫu
                    btn = page.locator("div.css-1alns4t",
                                       has_text=text).first
                    if await btn.count() == 0:
                        btn = page.get_by_text(text, exact=False).first

                    if await btn.is_visible():
                        await btn.scroll_into_view_if_needed()
                        await btn.click(force=True)
                        await page.wait_for_timeout(CLICK_WAIT)
                        break
                except Exception:
                    continue

            # Cuộn xuống thêm để bảng render xong
            await page.evaluate(
                "window.scrollBy({top: 600, behavior: 'smooth'})"
            )
            await page.wait_for_timeout(800)

            # ── BƯỚC 6: Bóc bảng thông số ────────────────────────────
            specs = await extract_specs_phongvu(page)

        except Exception as e:
            pass
        finally:
            try:
                await page.close()
            except Exception:
                pass

    return specs


# ─────────────────────────────────────────────────────────────────────────
# 🗂️  XỬ LÝ 1 FILE CSV
# ─────────────────────────────────────────────────────────────────────────
async def process_file(csv_path: Path, context: BrowserContext) -> dict:
    """
    Đọc file CSV, tìm các dòng có specifications rỗng,
    cào lại specs, cập nhật và ghi đè file gốc.

    Trả về dict thống kê.
    """
    print(f"\n{'─' * 60}")
    print(f"  📂 File: {csv_path.name}")

    # ── Đọc CSV ───────────────────────────────────────────────────────
    try:
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
    except Exception as e:
        print(f"  ❌ Không đọc được: {e}")
        return {"file": csv_path.name, "total": 0, "updated": 0, "failed": 0}

    # Tìm cột URL (cột đầu tiên hoặc tên 'url')
    url_col = df.columns[0]
    if "url" in df.columns:
        url_col = "url"

    # Tìm cột specifications
    spec_col = None
    for c in df.columns:
        if "spec" in c.lower():
            spec_col = c
            break
    if spec_col is None:
        print(f"  ⚠️  Không tìm thấy cột specifications. Bỏ qua.")
        return {"file": csv_path.name, "total": 0, "updated": 0, "failed": 0}

    # Xác định dòng cần cào lại: specs rỗng {} hoặc NaN
    def is_empty_spec(val) -> bool:
        if pd.isna(val):
            return True
        s = str(val).strip()
        return s in ("{}", "[]", "", "N/A", "nan")

    mask  = df[spec_col].apply(is_empty_spec)
    empty_idx = df[mask].index.tolist()

    if not empty_idx:
        print(f"  ✅ Không có dòng nào cần cào lại.")
        return {"file": csv_path.name, "total": 0, "updated": 0, "failed": 0}

    print(f"  📋 Tổng dòng specs rỗng: {len(empty_idx)}")

    # TEST_MODE: giới hạn số lượng
    if TEST_MODE and len(empty_idx) > TEST_LIMIT:
        empty_idx = empty_idx[:TEST_LIMIT]
        print(f"  🛠️  TEST: Chỉ xử lý {TEST_LIMIT} dòng đầu")

    # ── Backup file gốc ───────────────────────────────────────────────
    backup_dir = Path(BACKUP_DIR)
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts      = datetime.now().strftime("%Y%m%d_%H%M%S")
    bk_path = backup_dir / f"{csv_path.stem}_{ts}.csv"
    shutil.copy2(csv_path, bk_path)
    print(f"  💾 Backup → {bk_path.name}")

    # ── Cào đồng thời ─────────────────────────────────────────────────
    sem   = asyncio.Semaphore(MAX_TABS)
    urls  = df.loc[empty_idx, url_col].tolist()
    tasks = [scrape_specs(context, url, sem) for url in urls]

    updated = 0
    failed  = 0
    results: list[dict] = []

    with atqdm(total=len(tasks), desc=f"  {csv_path.stem[:30]}",
               unit="sp", ncols=85, colour="green") as pbar:
        for coro in asyncio.as_completed(tasks):
            specs_dict = await coro
            results.append(specs_dict)
            if specs_dict:
                updated += 1
            else:
                failed += 1
            pbar.set_postfix({"✅": updated, "❌": failed}, refresh=True)
            pbar.update(1)

    # ── Ghi ngược vào DataFrame ───────────────────────────────────────
    # as_completed không giữ thứ tự → cần map lại theo thứ tự gốc
    # Chạy lại tuần tự để lấy kết quả theo đúng thứ tự index
    sem2     = asyncio.Semaphore(MAX_TABS)
    tasks2   = [scrape_specs(context, df.loc[i, url_col], sem2)
                for i in empty_idx]
    ordered  = await asyncio.gather(*tasks2)

    updated2 = 0
    for idx, specs_dict in zip(empty_idx, ordered):
        if specs_dict:
            df.at[idx, spec_col] = json.dumps(specs_dict, ensure_ascii=False)
            updated2 += 1

    # Cập nhật cột updated_at/scraped_at nếu có
    ts_col = next(
        (c for c in df.columns if "updat" in c.lower() or "scrape" in c.lower()),
        None
    )
    if ts_col:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for idx in empty_idx:
            if not is_empty_spec(df.at[idx, spec_col]):
                df.at[idx, ts_col] = now

    # Ghi đè file gốc
    try:
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        print(f"  ✅ Đã cập nhật {updated2}/{len(empty_idx)} dòng → {csv_path.name}")
    except PermissionError:
        alt = csv_path.with_stem(csv_path.stem + "_updated")
        df.to_csv(alt, index=False, encoding="utf-8-sig")
        print(f"  ⚠️  File đang mở, lưu sang: {alt.name}")

    return {
        "file"   : csv_path.name,
        "total"  : len(empty_idx),
        "updated": updated2,
        "failed" : len(empty_idx) - updated2,
    }


# ─────────────────────────────────────────────────────────────────────────
# 🚀  MAIN
# ─────────────────────────────────────────────────────────────────────────
async def main():
    mode = "🛠️  TEST MODE" if TEST_MODE else "🚀  FULL MODE"
    print("╔══════════════════════════════════════════════════════════╗")
    print(f"║   PHONG VŨ RE-SCRAPER SPECS  —  {mode:<26}║")
    print("╚══════════════════════════════════════════════════════════╝")

    input_dir = Path(INPUT_DIR)
    if not input_dir.exists():
        print(f"❌ Không tìm thấy thư mục: {INPUT_DIR}")
        return

    # Tìm tất cả file CSV trong thư mục
    csv_files = sorted(input_dir.glob("*.csv"))
    if not csv_files:
        print(f"❌ Không có file CSV trong: {INPUT_DIR}")
        return

    print(f"\n📂 Thư mục input : {INPUT_DIR}")
    print(f"📁 Backup        : {BACKUP_DIR}")
    print(f"📋 Số file CSV   : {len(csv_files)}")
    for f in csv_files:
        print(f"   • {f.name}")

    start = time.time()
    summary: list[dict] = []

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
        await context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )

        for csv_path in csv_files:
            stat = await process_file(csv_path, context)
            summary.append(stat)

        await browser.close()

    # ── Báo cáo tổng kết ──────────────────────────────────────────────
    elapsed = time.time() - start
    h, m, s = int(elapsed//3600), int((elapsed%3600)//60), int(elapsed%60)

    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║              TỔNG KẾT RE-SCRAPER PHONG VŨ               ║")
    print("╠══════════════════════════════════════════════════════════╣")
    df_sum = pd.DataFrame(summary)
    if not df_sum.empty:
        print(df_sum.to_string(index=False))
        print(f"║  Tổng dòng cào : {df_sum['total'].sum():>6}                          ║")
        print(f"║  Thành công    : {df_sum['updated'].sum():>6}                          ║")
        print(f"║  Thất bại      : {df_sum['failed'].sum():>6}                          ║")
    print(f"║  Thời gian     : {h:02d}:{m:02d}:{s:02d}                           ║")
    print("╚══════════════════════════════════════════════════════════╝")

    if TEST_MODE:
        print(f"\n💡 Test OK? Đổi TEST_MODE = False để xử lý toàn bộ.\n")


if __name__ == "__main__":
    asyncio.run(main())