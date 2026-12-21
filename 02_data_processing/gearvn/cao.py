"""
GearVN Product Data Scraper
============================
Usage:
    python gearvn_scraper.py --mode test    # Cào 5 URL đầu tiên
    python gearvn_scraper.py --mode full    # Cào toàn bộ 1494 dòng

Requirements:
    pip install playwright pandas asyncio
    playwright install chromium
"""

import asyncio
import argparse
import csv
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright, Page, TimeoutError as PlaywrightTimeoutError

# ─────────────────────────────────────────────
# CẤU HÌNH
# ─────────────────────────────────────────────
INPUT_CSV = r"D:\DACSM\02_data_processing\gearvn\gearvn_master_clean.csv"
OUTPUT_DIR = Path(__file__).parent                       # Cùng thư mục với script
CONCURRENCY = 15                                          # Số tab chạy song song
SHOP_NAME   = "GearVN"
TIMEOUT_MS  = 20_000                                      # Timeout mỗi thao tác (ms)

# Selectors cho các nút mở rộng bảng
EXPAND_CONFIGS = [
    {
        "name":        "thong_so_tom_tat",
        "open_sel":    [".expandable-btn", "[data-target='#tblSummaryAttribute']",
                        "a[href='#tblSummaryAttribute']", ".btn-show-more-spec"],
        "table_sel":   ["#tblSummaryAttribute", ".spec-summary-table",
                        "table.product-summary-specs"],
        "close_sel":   [".expandable-btn.active", ".close-spec", ".btn-close-spec",
                        "[data-dismiss='modal']", ".modal-close"],
    },
    {
        "name":        "thong_so_ky_thuat_core",
        "open_sel":    ["#gvn-specs-core-btn", "[data-target='#gvn-specs-core-table']",
                        "a[href='#gvn-specs-core-table']"],
        "table_sel":   ["#gvn-specs-core-table"],
        "close_sel":   ["#gvn-specs-core-btn.active", ".close-core-spec",
                        "#gvn-specs-core-close", "[data-dismiss='modal']"],
    },
    {
        "name":        "thong_so_chi_tiet",
        "open_sel":    ["[data-target='#tblGeneralAttribute']",
                        "a[href='#tblGeneralAttribute']",
                        ".btn-show-spec", ".show-full-spec"],
        "table_sel":   ["#tblGeneralAttribute", ".product-general-specs",
                        "table.specs-detail"],
        "close_sel":   [".btn-show-spec.active", ".close-detail-spec",
                        "[data-dismiss='modal']", ".modal .close"],
    },
]

# ─────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("gearvn_scraper.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("gearvn")


# ─────────────────────────────────────────────
# HELPER: ĐỌC FILE CSV ĐẦU VÀO
# ─────────────────────────────────────────────
def load_input_urls(path: str, limit: int | None = None) -> list[dict]:
    """
    Đọc file CSV, tự phát hiện cột URL.
    Trả về list[dict] với key 'url', 'category' (nếu có).
    """
    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()

    # Tự động tìm cột URL
    url_col = None
    for col in df.columns:
        sample = df[col].dropna().astype(str).head(10)
        if sample.str.startswith("http").sum() >= 3:
            url_col = col
            break
    if url_col is None:
        raise ValueError(f"Không tìm thấy cột URL trong file: {path}\n"
                         f"Các cột hiện có: {list(df.columns)}")
    log.info(f"Phát hiện cột URL: '{url_col}' | Tổng dòng: {len(df)}")

    # Tìm cột category (nếu có)
    cat_col = next((c for c in df.columns
                    if "categ" in c.lower() or "danh_muc" in c.lower()
                    or "loai" in c.lower()), None)

    records = []
    for _, row in df.iterrows():
        url = str(row[url_col]).strip()
        if not url.startswith("http"):
            continue
        records.append({
            "url":      url,
            "category": str(row[cat_col]).strip() if cat_col else "N/A",
        })

    if limit:
        records = records[:limit]
    return records


# ─────────────────────────────────────────────
# HELPER: TRÍCH XUẤT DỮ LIỆU BẢNG
# ─────────────────────────────────────────────
async def extract_table(page: Page, table_selector: str) -> str:
    """
    Trích xuất dữ liệu từ bảng HTML thành chuỗi JSON dạng {key: value}.
    Hỗ trợ cả bảng <tr><td> và bảng dạng dl/dt/dd.
    """
    try:
        # Thử bảng dạng <table>
        rows = await page.query_selector_all(f"{table_selector} tr")
        if rows:
            result = {}
            for row in rows:
                cells = await row.query_selector_all("td, th")
                texts = [((await c.inner_text()) or "").strip() for c in cells]
                texts = [t for t in texts if t]
                if len(texts) >= 2:
                    result[texts[0]] = texts[1]
                elif len(texts) == 1:
                    result[texts[0]] = ""
            if result:
                return json.dumps(result, ensure_ascii=False)

        # Thử dạng dl/dt/dd
        dls = await page.query_selector_all(f"{table_selector} dl")
        if dls:
            result = {}
            for dl in dls:
                dts = await dl.query_selector_all("dt")
                dds = await dl.query_selector_all("dd")
                for dt, dd in zip(dts, dds):
                    k = ((await dt.inner_text()) or "").strip()
                    v = ((await dd.inner_text()) or "").strip()
                    if k:
                        result[k] = v
            if result:
                return json.dumps(result, ensure_ascii=False)

        # Thử lấy toàn bộ text của bảng
        el = await page.query_selector(table_selector)
        if el:
            text = (await el.inner_text() or "").strip()
            if text:
                return text[:2000]           # Giới hạn 2000 ký tự

    except Exception as e:
        log.debug(f"extract_table({table_selector}): {e}")

    return "N/A"


# ─────────────────────────────────────────────
# LOGIC CÀO TUẦN TỰ (SEQUENTIAL PARSING)
# ─────────────────────────────────────────────
async def try_click(page: Page, selectors: list[str]) -> str | None:
    """Thử click lần lượt các selector, trả về selector đã click được."""
    for sel in selectors:
        try:
            btn = page.locator(sel).first
            if await btn.count() > 0 and await btn.is_visible():
                await btn.click(timeout=5_000)
                return sel
        except Exception:
            continue
    return None


async def extract_spec_section(page: Page, cfg: dict) -> str:
    """
    Mở bảng -> đợi hiện -> bóc dữ liệu -> đóng bảng -> đợi ẩn.
    Trả về chuỗi JSON hoặc 'N/A'.
    """
    section_name = cfg["name"]
    data = "N/A"

    # ── BƯỚC 1: Kiểm tra bảng đã visible sẵn chưa ──
    for tbl_sel in cfg["table_sel"]:
        try:
            el = page.locator(tbl_sel).first
            if await el.count() > 0 and await el.is_visible():
                log.debug(f"  [{section_name}] Bảng đã visible sẵn.")
                data = await extract_table(page, tbl_sel)
                # Thử đóng nếu cần
                await try_click(page, cfg["close_sel"])
                await page.wait_for_timeout(300)
                return data
        except Exception:
            pass

    # ── BƯỚC 2: Click nút MỞ ──
    clicked_open = await try_click(page, cfg["open_sel"])
    if not clicked_open:
        log.debug(f"  [{section_name}] Không tìm thấy nút mở.")
        return "N/A"

    # ── BƯỚC 3: Đợi bảng HIỆN ──
    table_visible = False
    for tbl_sel in cfg["table_sel"]:
        try:
            await page.wait_for_selector(tbl_sel, state="visible", timeout=TIMEOUT_MS)
            table_visible = True
            data = await extract_table(page, tbl_sel)
            log.debug(f"  [{section_name}] Đã bóc dữ liệu từ '{tbl_sel}'.")
            break
        except PlaywrightTimeoutError:
            continue

    if not table_visible:
        log.debug(f"  [{section_name}] Bảng không hiện sau khi click mở.")

    # ── BƯỚC 4: Click nút ĐÓNG ──
    clicked_close = await try_click(page, cfg["close_sel"])

    if clicked_close:
        # ── BƯỚC 5: Đợi bảng ẨN (state='hidden') ──
        for tbl_sel in cfg["table_sel"]:
            try:
                await page.wait_for_selector(tbl_sel, state="hidden", timeout=8_000)
                log.debug(f"  [{section_name}] Bảng đã đóng.")
                break
            except PlaywrightTimeoutError:
                pass
    else:
        # Không tìm thấy nút đóng -> nhấn Escape hoặc scroll
        try:
            await page.keyboard.press("Escape")
        except Exception:
            pass
        await page.wait_for_timeout(500)

    return data


# ─────────────────────────────────────────────
# HÀM CÀO MỘT URL
# ─────────────────────────────────────────────
async def scrape_product(page: Page, record: dict) -> dict:
    """Cào toàn bộ thông tin một sản phẩm từ URL."""
    url      = record["url"]
    category = record["category"]

    empty = {
        "product_name":           "N/A",
        "sku":                    "N/A",
        "price":                  "N/A",
        "product_url":            url,
        "shop_name":              SHOP_NAME,
        "category":               category,
        "thong_so_tom_tat":       "N/A",
        "thong_so_ky_thuat_core": "N/A",
        "thong_so_chi_tiet":      "N/A",
    }

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await page.wait_for_timeout(1_500)     # Đợi JS load

        # ── Tên sản phẩm ──
        for sel in ["h1.product-name", "h1.title", "h1[itemprop='name']",
                    ".product-title h1", "h1"]:
            try:
                el = page.locator(sel).first
                if await el.count() > 0:
                    name = (await el.inner_text()).strip()
                    if name:
                        empty["product_name"] = name
                        break
            except Exception:
                pass

        # ── Giá ──
        for sel in [".product-price .price", ".box-price .price",
                    "[itemprop='price']", ".product__price",
                    ".price-box .price", "span.price"]:
            try:
                el = page.locator(sel).first
                if await el.count() > 0:
                    price_raw = (await el.inner_text()).strip()
                    # Loại ký tự không phải số, dấu chấm, phẩy
                    price_clean = re.sub(r"[^\d.,]", "", price_raw)
                    if price_clean:
                        empty["price"] = price_clean
                        break
            except Exception:
                pass

        # ── SKU / Mã sản phẩm ──
        for sel in [".product-sku", ".sku", "[itemprop='sku']",
                    ".product-code", ".item-code"]:
            try:
                el = page.locator(sel).first
                if await el.count() > 0:
                    sku_text = (await el.inner_text()).strip()
                    sku_match = re.search(r"[\w\-]{4,30}", sku_text)
                    if sku_match:
                        empty["sku"] = sku_match.group()
                        break
            except Exception:
                pass

        # ── Bóc tuần tự 3 bảng thông số ──
        for cfg in EXPAND_CONFIGS:
            result = await extract_spec_section(page, cfg)
            empty[cfg["name"]] = result
            # Nghỉ ngắn giữa mỗi bảng để tránh race condition
            await page.wait_for_timeout(400)

    except PlaywrightTimeoutError:
        log.warning(f"Timeout khi tải: {url}")
    except Exception as e:
        log.error(f"Lỗi scrape {url}: {e}")

    return empty


# ─────────────────────────────────────────────
# WORKER (CHẠY SONG SONG)
# ─────────────────────────────────────────────
async def worker(
    browser,
    sem: asyncio.Semaphore,
    record: dict,
    idx: int,
    total: int,
    results: list,
):
    async with sem:
        page = await browser.new_page()
        try:
            data = await scrape_product(page, record)
            results.append(data)
            log.info(f"Đã cào {idx}/{total} | {data['product_name'][:60]}")
        except Exception as e:
            log.error(f"Worker lỗi [{idx}/{total}] {record['url']}: {e}")
            results.append({
                "product_name": "ERROR", "sku": "N/A", "price": "N/A",
                "product_url": record["url"], "shop_name": SHOP_NAME,
                "category": record["category"],
                "thong_so_tom_tat": "N/A",
                "thong_so_ky_thuat_core": "N/A",
                "thong_so_chi_tiet": "N/A",
            })
        finally:
            await page.close()


# ─────────────────────────────────────────────
# XUẤT CSV
# ─────────────────────────────────────────────
COLUMNS = [
    "product_name", "sku", "price", "product_url",
    "shop_name", "category",
    "thong_so_tom_tat", "thong_so_ky_thuat_core", "thong_so_chi_tiet",
]

def save_csv(results: list[dict], output_path: Path):
    df = pd.DataFrame(results, columns=COLUMNS)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    log.info(f"✅ Đã lưu {len(df)} dòng → {output_path}")


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
async def main(mode: str):
    # Đọc dữ liệu đầu vào
    limit = 5 if mode == "test" else None
    records = load_input_urls(INPUT_CSV, limit=limit)
    total   = len(records)
    log.info(f"Mode: {mode.upper()} | Tổng URL cần cào: {total}")

    # File đầu ra
    date_str    = datetime.now().strftime("%Y%m%d")
    suffix      = "_test" if mode == "test" else ""
    output_path = OUTPUT_DIR / f"gearvn_full_data_{date_str}{suffix}.csv"

    results: list[dict] = []
    sem = asyncio.Semaphore(CONCURRENCY)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        )

        tasks = [
            worker(browser, sem, rec, idx + 1, total, results)
            for idx, rec in enumerate(records)
        ]

        # Chạy toàn bộ task song song (Semaphore tự giới hạn CONCURRENCY)
        await asyncio.gather(*tasks)
        await browser.close()

    # Sắp xếp kết quả theo thứ tự URL đầu vào
    url_order = {rec["url"]: i for i, rec in enumerate(records)}
    results.sort(key=lambda r: url_order.get(r["product_url"], 9999))

    save_csv(results, output_path)

    # Tóm tắt
    ok  = sum(1 for r in results if r["product_name"] not in ("N/A", "ERROR"))
    log.info(f"─── KẾT QUẢ: {ok}/{total} sản phẩm cào thành công ───")
    if mode == "test":
        log.info("📋 Kiểm tra file CSV để xác nhận cấu trúc cột trước khi chạy full.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GearVN Scraper")
    parser.add_argument(
        "--mode",
        choices=["test", "full"],
        default="test",
        help="'test' = 5 URL, 'full' = toàn bộ",
    )
    args = parser.parse_args()

    try:
        asyncio.run(main(args.mode))
    except KeyboardInterrupt:
        log.warning("Đã dừng bởi người dùng (Ctrl+C).")