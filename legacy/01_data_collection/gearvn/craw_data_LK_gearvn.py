"""
╔══════════════════════════════════════════════════════════════════════════╗
║   GEARVN — CẬP NHẬT GIÁ GỐC & % GIẢM GIÁ  (Playwright Async)  v1.0    ║
║   Input  : gearvn_master_clean.csv  (đọc URL từ cột 'url')              ║
║   Output : đè thêm 2 cột mới vào CÙNG FILE                              ║
║            original_price  — giá gốc (<del>...)                         ║
║            discount_percent — % giảm (.pro-percent)                     ║
║   Tính năng: Smart Resume · Real-time save · Checkpoint · tqdm           ║
╚══════════════════════════════════════════════════════════════════════════╝

HTML mẫu GearVN:
    <div class="product-price ...">
        <span class="pro-price a">16.990.000₫</span>   ← current_price (đã có)
        <del>19.990.000₫</del>                         ← original_price (MỚI)
        <span class="pro-percent">-15%</span>          ← discount_percent (MỚI)
    </div>

Cài đặt:
    pip install playwright pandas tqdm
    python -m playwright install chromium

Chạy:
    python update_price_gearvn.py
"""

import asyncio
import re
import time
import threading
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright, BrowserContext, Page
from tqdm.asyncio import tqdm as atqdm

# ─────────────────────────────────────────────────────────────────────────
# ⚙️  CẤU HÌNH
# ─────────────────────────────────────────────────────────────────────────
CSV_FILE = "D:\\DACSM\\02_data_processing\\gearvn\\gearvn_master_clean.csv"   # ← File master (đọc URL + đè kết quả)

# TEST_MODE = True  → chỉ cào TEST_LIMIT dòng đầu chưa có dữ liệu
TEST_MODE  = False
TEST_LIMIT = 10

MAX_CONCURRENT_TABS = 5      # Tăng/giảm nếu bị chặn IP
PAGE_TIMEOUT        = 45_000 # ms
ELEM_TIMEOUT        = 10_000 # ms

CHECKPOINT_EVERY = 100
CHECKPOINT_DIR   = "checkpoints_price_update"

# Tên 2 cột mới sẽ được thêm/cập nhật
COL_ORIG    = "original_price"    # int  — giá gốc (VNĐ)
COL_DISC    = "discount_percent"  # str  — vd: "-15%"


# ─────────────────────────────────────────────────────────────────────────
# 🧹  TIỆN ÍCH
# ─────────────────────────────────────────────────────────────────────────
def clean_price(text: str) -> int:
    """
    '19.990.000₫' → 19990000
    'Liên hệ' / rỗng → 0
    """
    if not text:
        return 0
    if re.search(r"liên\s*hệ|contact", text, re.IGNORECASE):
        return 0
    digits = re.sub(r"[^\d]", "", text)
    return int(digits) if digits else 0


# ─────────────────────────────────────────────────────────────────────────
# 🗄️  ĐỌC & CHUẨN BỊ DATAFRAME
# ─────────────────────────────────────────────────────────────────────────
def load_csv(path: str) -> pd.DataFrame:
    """Đọc CSV, thêm 2 cột mới nếu chưa có."""
    df = pd.read_csv(path, encoding="utf-8-sig")

    if COL_ORIG not in df.columns:
        df[COL_ORIG] = pd.NA
    if COL_DISC not in df.columns:
        df[COL_DISC] = pd.NA

    return df


def get_pending_indices(df: pd.DataFrame) -> list[int]:
    """
    Trả về danh sách index các dòng CẦN cào:
    — Dòng mà CẢ HAI cột original_price và discount_percent đều NaN/NA
    (dòng đã có ít nhất 1 cột → bỏ qua)
    """
    mask_orig = df[COL_ORIG].isna()
    mask_disc = df[COL_DISC].isna()
    return df[mask_orig & mask_disc].index.tolist()


def save_csv(df: pd.DataFrame, path: str) -> None:
    """Lưu an toàn: ghi ra file .tmp trước rồi rename."""
    tmp = path + ".tmp"
    df.to_csv(tmp, index=False, encoding="utf-8-sig")
    shutil.move(tmp, path)


# ─────────────────────────────────────────────────────────────────────────
# 💾  CHECKPOINT
# ─────────────────────────────────────────────────────────────────────────
_ckpt_lock = threading.Lock()

def save_checkpoint(df: pd.DataFrame, count: int) -> None:
    with _ckpt_lock:
        try:
            Path(CHECKPOINT_DIR).mkdir(parents=True, exist_ok=True)
            dest = Path(CHECKPOINT_DIR) / f"ckpt_{count:05d}.csv"
            df.to_csv(dest, index=False, encoding="utf-8-sig")
            print(f"\n  💾 Checkpoint [{count}] → {dest}")
        except Exception as e:
            print(f"\n  ⚠️  Checkpoint lỗi: {e}")


# ─────────────────────────────────────────────────────────────────────────
# 🕷️  SCRAPER — Cào 1 URL, chỉ lấy giá gốc + % giảm
# ─────────────────────────────────────────────────────────────────────────
async def scrape_price_info(
    context: BrowserContext,
    url: str,
    sem: asyncio.Semaphore
) -> dict:
    """
    Trả về dict với 2 key:
        original_price   : int   (0 nếu không tìm thấy)
        discount_percent : str   ('' nếu không tìm thấy)
    """
    result = {COL_ORIG: 0, COL_DISC: ""}

    async with sem:
        page: Page = await context.new_page()

        # Chặn ảnh/font/media để cào nhanh hơn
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

            # Chờ khu vực giá load xong
            try:
                await page.wait_for_selector(".product-price", timeout=ELEM_TIMEOUT)
            except Exception:
                pass  # Tiếp tục thử dù timeout

            # ── GIÁ GỐC: thẻ <del> bên trong .product-price ────────────
            # HTML: <del>19.990.000₫</del>
            orig_selectors = [
                ".product-price del",
                ".pro-price-wrap del",
                "del",              # fallback rộng nhất
            ]
            for sel in orig_selectors:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = (await el.inner_text()).strip()
                        price = clean_price(txt)
                        if price > 0:
                            result[COL_ORIG] = price
                            break
                except Exception:
                    continue

            # ── % GIẢM GIÁ: .pro-percent ────────────────────────────────
            # HTML: <span class="pro-percent">-15%</span>
            disc_selectors = [
                ".pro-percent",
                "[class*='pro-percent']",
                ".product-price .percent",
                "[class*='discount']",
            ]
            for sel in disc_selectors:
                try:
                    el = page.locator(sel).first
                    if await el.count() > 0:
                        txt = (await el.inner_text()).strip()
                        if txt:
                            result[COL_DISC] = txt
                            break
                except Exception:
                    continue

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
    print("║  GEARVN — CẬP NHẬT GIÁ GỐC & % GIẢM GIÁ  v1.0          ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print(f"\n📂 File CSV : {CSV_FILE}")

    # ── Đọc CSV ────────────────────────────────────────────────────────
    if not Path(CSV_FILE).exists():
        print(f"❌ Không tìm thấy file: {CSV_FILE}")
        return

    df = load_csv(CSV_FILE)
    print(f"  📊 Tổng dòng        : {len(df):,}")

    pending_idx = get_pending_indices(df)
    print(f"  ✅ Đã có dữ liệu    : {len(df) - len(pending_idx):,}  (bỏ qua)")
    print(f"  🔄 Cần cào          : {len(pending_idx):,}")

    if not pending_idx:
        print("\n✅ Tất cả dòng đã có đủ dữ liệu. Không cần làm gì.")
        return

    # ── Chọn chế độ ────────────────────────────────────────────────────
    if TEST_MODE:
        pending_idx = pending_idx[:TEST_LIMIT]
        print(f"\n🛠️  TEST MODE — chỉ cào {len(pending_idx)} dòng")
    else:
        print(f"\n🚀 FULL MODE — cào {len(pending_idx):,} dòng")

    stats  = {"ok": 0, "no_orig": 0, "error": 0}
    start  = time.time()

    # ── Playwright ─────────────────────────────────────────────────────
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

        sem = asyncio.Semaphore(MAX_CONCURRENT_TABS)

        # Map index → coroutine
        tasks = {
            idx: scrape_price_info(context, df.at[idx, "url"], sem)
            for idx in pending_idx
        }

        # ── Progress bar ──────────────────────────────────────────────
        with atqdm(
            total=len(tasks),
            desc="GearVN Price",
            unit="sp", ncols=90, colour="cyan"
        ) as pbar:
            done_count = 0

            for idx, coro in zip(tasks.keys(), asyncio.as_completed(tasks.values())):
                result = await coro

                # Ghi kết quả vào DataFrame
                df.at[idx, COL_ORIG] = result[COL_ORIG]
                df.at[idx, COL_DISC] = result[COL_DISC]

                # Thống kê
                if result[COL_ORIG] > 0:
                    stats["ok"] += 1
                elif result[COL_DISC] != "":
                    stats["no_orig"] += 1  # có % giảm nhưng không có giá gốc
                else:
                    stats["error"] += 1

                done_count += 1

                # ── Lưu CSV liên tục (mỗi lần 1 dòng) ───────────────
                # Để tiết kiệm IO, lưu định kỳ mỗi 10 dòng
                if done_count % 10 == 0 or done_count == len(tasks):
                    save_csv(df, CSV_FILE)

                # ── Checkpoint ────────────────────────────────────────
                if (not TEST_MODE
                        and CHECKPOINT_EVERY > 0
                        and done_count % CHECKPOINT_EVERY == 0):
                    df_snap = df.copy()
                    threading.Thread(
                        target=save_checkpoint,
                        args=(df_snap, done_count),
                        daemon=True,
                    ).start()

                pbar.set_postfix({
                    "✅ có giá gốc": stats["ok"],
                    "⚠ thiếu": stats["no_orig"],
                    "❌ lỗi": stats["error"],
                }, refresh=True)
                pbar.update(1)

        await browser.close()

    # ── Lưu lần cuối ───────────────────────────────────────────────────
    save_csv(df, CSV_FILE)

    # ── Báo cáo ────────────────────────────────────────────────────────
    elapsed = time.time() - start
    h = int(elapsed // 3600)
    m = int((elapsed % 3600) // 60)
    s = int(elapsed % 60)
    rate = sum(stats.values()) / elapsed * 60 if elapsed > 0 else 0

    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║              KẾT QUẢ CẬP NHẬT GIÁ                       ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  ✅ Có đủ giá gốc + % giảm  : {stats['ok']:>6,}                  ║")
    print(f"║  ⚠️  Chỉ có 1 trong 2 trường : {stats['no_orig']:>6,}                  ║")
    print(f"║  ❌ Không lấy được gì        : {stats['error']:>6,}                  ║")
    print(f"║  ⏱️  Thời gian               : {h:02d}:{m:02d}:{s:02d}               ║")
    print(f"║  🚀 Tốc độ                  : {rate:>6.1f} sp/phút           ║")
    print(f"║  📁 {CSV_FILE:<50}║")
    print("╚══════════════════════════════════════════════════════════╝")

    # ── Preview ────────────────────────────────────────────────────────
    try:
        df_check = pd.read_csv(CSV_FILE, encoding="utf-8-sig")
        print("\n📋 PREVIEW 5 DÒNG CÓ GIÁ GỐC:")
        sample = df_check[df_check[COL_ORIG] > 0].head(5)
        print(sample[["product_name", "current_price", COL_ORIG, COL_DISC]].to_string(index=False))

        filled    = df_check[COL_ORIG].notna().sum()
        pct_filled = filled / len(df_check) * 100
        print(f"\n  📊 {filled:,}/{len(df_check):,} dòng đã có original_price ({pct_filled:.1f}%)")

        discount_count = (df_check[COL_ORIG] > df_check["current_price"]).sum()
        print(f"  🔖 Sản phẩm đang giảm giá  : {discount_count:,}")
    except Exception as e:
        print(f"  ⚠️  Preview lỗi: {e}")

    if TEST_MODE:
        print(f"\n💡 Test OK? Đổi TEST_MODE = False rồi chạy lại để cập nhật toàn bộ.")
    else:
        print(f"\n💡 File đã được cập nhật: {CSV_FILE}")


# ─────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    asyncio.run(main())