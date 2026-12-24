"""
╔══════════════════════════════════════════════════════════════════════════╗
║  NGUYENCONGPC — CÀO GIÁ GỐC & % GIẢM GIÁ  (Playwright + BS4)  v1.0     ║
║                                                                          ║
║  Input  : D:\DACSM\02_data_processing\nguyencongpc_master_clean.csv     ║
║  Output : D:\DACSM\03_feature_engineering\nguyencongpc_enriched.csv     ║
║                                                                          ║
║  HTML mục tiêu:                                                          ║
║    Giá gốc → <span class="market-price-detail font-weight-500">         ║
║                  27.990.000₫</span>                                      ║
║    % Giảm  → Tự tính: (orig - current) / orig * 100                     ║
║                                                                          ║
║  Fallback (không có KM):                                                 ║
║    original_price   = current_price  (lấy từ CSV)                        ║
║    discount_percent = 0.0                                                ║
║                                                                          ║
║  Tính năng: TEST_MODE · Smart Resume · Checkpoint · tqdm                 ║
╚══════════════════════════════════════════════════════════════════════════╝

Cài đặt:
    pip install playwright pandas beautifulsoup4 tqdm
    python -m playwright install chromium

Chạy:
    python update_price_nguyencongpc.py
"""

import asyncio
import re
import time
import threading
import shutil
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright, BrowserContext, Page
from tqdm.asyncio import tqdm as atqdm


# ═════════════════════════════════════════════════════════════════════════
# ⚙️  CẤU HÌNH — CHỈ SỬA TRONG BLOCK NÀY
# ═════════════════════════════════════════════════════════════════════════
INPUT_CSV  = r"D:\DACSM\02_data_processing\nguyencongPC\nguyencongpc_master_clean.csv"
OUTPUT_CSV = r"D:\DACSM\03_feature_engineering\nguyencongpc_enriched.csv"

# TEST_MODE = True → chỉ cào 5 dòng đầu (kiểm tra trước khi chạy toàn bộ)
TEST_MODE  = False
TEST_LIMIT = 5

MAX_CONCURRENT_TABS = 10       # Giảm xuống 2 nếu bị chặn IP
PAGE_TIMEOUT        = 60_000  # ms — timeout page.goto()
RENDER_WAIT         = 2_000   # ms — chờ JS render giá

CHECKPOINT_EVERY = 100
CHECKPOINT_DIR   = r"D:\DACSM\03_feature_engineering\checkpoints_nguyencongpc"

# Tên cột output
COL_ORIG = "original_price"    # int   — giá gốc (VNĐ)
COL_DISC = "discount_percent"  # float — vd: 23.5  (đã tính sẵn)


# ═════════════════════════════════════════════════════════════════════════
# 🧹  TIỆN ÍCH XỬ LÝ TEXT
# ═════════════════════════════════════════════════════════════════════════
def parse_price(text: str) -> int:
    """
    '27.990.000₫'  →  27990000
    Xóa dấu chấm, ký tự đ/₫ và khoảng trắng, convert sang int.
    Trả về 0 nếu không parse được.
    """
    if not text:
        return 0
    # Xóa tất cả ký tự không phải chữ số
    cleaned = re.sub(r"[^\d]", "", text.strip())
    return int(cleaned) if cleaned else 0


def calc_discount(original: int, current: int) -> float:
    """
    Tính % giảm giá theo công thức:
        round((original - current) / original * 100, 1)
    Trả về 0.0 nếu original <= 0 hoặc không có giảm giá.
    """
    if original <= 0 or current >= original:
        return 0.0
    return round((original - current) / original * 100, 1)


# ═════════════════════════════════════════════════════════════════════════
# 🗄️  ĐỌC / GHI CSV
# ═════════════════════════════════════════════════════════════════════════
def load_input_csv(path: str) -> pd.DataFrame:
    """Đọc CSV gốc, thêm 2 cột mới nếu chưa có."""
    df = pd.read_csv(path, encoding="utf-8-sig")

    if COL_ORIG not in df.columns:
        df[COL_ORIG] = pd.NA
    if COL_DISC not in df.columns:
        df[COL_DISC] = pd.NA

    return df


def get_pending_indices(df: pd.DataFrame) -> list[int]:
    """
    Trả về index các dòng CẦN cào:
    dòng mà CẢ HAI cột đều NaN (smart resume — chạy lại không mất công).
    """
    mask = df[COL_ORIG].isna() & df[COL_DISC].isna()
    return df[mask].index.tolist()


def reorder_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Đảm bảo 3 cột current_price / original_price / discount_percent
    đứng cạnh nhau, ngay sau product_name (hoặc sau url nếu không có).
    """
    price_cols = ["current_price", COL_ORIG, COL_DISC]
    other_cols = [c for c in df.columns if c not in price_cols]

    anchor = "product_name" if "product_name" in other_cols else "url"
    try:
        pos = other_cols.index(anchor) + 1
    except ValueError:
        pos = len(other_cols)

    final_order = other_cols[:pos] + price_cols + other_cols[pos:]
    return df[[c for c in final_order if c in df.columns]]


def save_csv(df: pd.DataFrame, path: str) -> None:
    """Ghi an toàn: ghi ra .tmp trước rồi rename."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = path + ".tmp"
    df.to_csv(tmp, index=False, encoding="utf-8-sig")
    shutil.move(tmp, path)


# ═════════════════════════════════════════════════════════════════════════
# 💾  CHECKPOINT
# ═════════════════════════════════════════════════════════════════════════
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


# ═════════════════════════════════════════════════════════════════════════
# 🕷️  SCRAPER — Cào 1 URL từ nguyencongpc.vn
# ═════════════════════════════════════════════════════════════════════════
async def scrape_nguyencongpc(
    context: BrowserContext,
    url: str,
    current_price: int,   # fallback + dùng để tính % giảm
    sem: asyncio.Semaphore,
) -> dict:
    """
    Trả về dict:
        original_price   : int   — giá gốc (VNĐ)
        discount_percent : float — vd: 23.5
    """
    # Mặc định = fallback (không có khuyến mãi)
    result = {COL_ORIG: current_price, COL_DISC: 0.0}

    async with sem:
        page: Page = await context.new_page()

        # Chặn media nặng để tăng tốc độ
        async def block_heavy(route):
            if route.request.resource_type in ("image", "media", "font", "stylesheet"):
                await route.abort()
            else:
                await route.continue_()

        await page.route("**/*", block_heavy)

        try:
            # ── Load trang ───────────────────────────────────────────────
            await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=PAGE_TIMEOUT,
            )

            # ── Chờ JS render giá ─────────────────────────────────────────
            await page.wait_for_timeout(RENDER_WAIT)

            # ── Lấy HTML và parse bằng BeautifulSoup ─────────────────────
            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            # ── Giá gốc ──────────────────────────────────────────────────
            # <span class="market-price-detail font-weight-500">27.990.000₫</span>
            # Class có thể chứa thêm các class khác nên dùng regex để match
            orig_tag = soup.find(
                "span",
                class_=lambda c: c and "market-price-detail" in c,
            )

            if orig_tag:
                orig_text = orig_tag.get_text(strip=True)
                orig = parse_price(orig_text)

                if orig > 0:
                    result[COL_ORIG] = orig
                    # ── Tính % giảm giá theo công thức bắt buộc ──────────
                    result[COL_DISC] = calc_discount(orig, current_price)

        except Exception:
            # Giữ nguyên fallback nếu lỗi
            pass
        finally:
            await page.close()

    return result


# ═════════════════════════════════════════════════════════════════════════
# 🚀  MAIN
# ═════════════════════════════════════════════════════════════════════════
async def main():
    print("╔══════════════════════════════════════════════════════════╗")
    print("║  NGUYENCONGPC — CÀO GIÁ GỐC & % GIẢM GIÁ  v1.0          ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print(f"\n📂 Input  : {INPUT_CSV}")
    print(f"📂 Output : {OUTPUT_CSV}")

    # ── Kiểm tra file ─────────────────────────────────────────────────────
    if not Path(INPUT_CSV).exists():
        print(f"\n❌ Không tìm thấy file input: {INPUT_CSV}")
        return

    # ── Đọc CSV ───────────────────────────────────────────────────────────
    df = load_input_csv(INPUT_CSV)
    print(f"\n  📊 Tổng dòng        : {len(df):,}")

    pending_idx = get_pending_indices(df)
    already     = len(df) - len(pending_idx)
    print(f"  ✅ Đã có dữ liệu    : {already:,}  (bỏ qua)")
    print(f"  🔄 Cần cào          : {len(pending_idx):,}")

    if not pending_idx:
        print("\n✅ Tất cả dòng đã có đủ dữ liệu. Xuất file output...")
        save_csv(reorder_columns(df), OUTPUT_CSV)
        print(f"📁 Đã lưu: {OUTPUT_CSV}")
        return

    # ── TEST MODE ──────────────────────────────────────────────────────────
    if TEST_MODE:
        pending_idx = pending_idx[:TEST_LIMIT]
        print(f"\n🛠️  TEST MODE — chỉ cào {len(pending_idx)} dòng đầu")
    else:
        print(f"\n🚀 FULL MODE — cào {len(pending_idx):,} dòng")

    stats = {"has_discount": 0, "no_discount": 0}
    start = time.time()

    # ── Playwright ────────────────────────────────────────────────────────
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
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            extra_http_headers={"Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8"},
        )
        await context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"
        )

        sem = asyncio.Semaphore(MAX_CONCURRENT_TABS)

        # ── Tạo tasks ──────────────────────────────────────────────────────
        idx_list  = list(pending_idx)
        coro_list = [
            scrape_nguyencongpc(
                context,
                df.at[idx, "url"],
                int(df.at[idx, "current_price"])
                    if pd.notna(df.at[idx, "current_price"]) else 0,
                sem,
            )
            for idx in idx_list
        ]

        done_count = 0

        with atqdm(
            total=len(idx_list),
            desc="NguyenCongPC",
            unit="sp", ncols=95, colour="yellow",
        ) as pbar:
            for idx, coro in zip(idx_list, asyncio.as_completed(coro_list)):
                result = await coro

                # Ghi vào DataFrame
                df.at[idx, COL_ORIG] = result[COL_ORIG]
                df.at[idx, COL_DISC] = result[COL_DISC]

                # Thống kê
                if result[COL_DISC] > 0:
                    stats["has_discount"] += 1
                else:
                    stats["no_discount"] += 1

                done_count += 1

                # Lưu định kỳ mỗi 10 dòng → không mất dữ liệu nếu crash
                if done_count % 10 == 0 or done_count == len(idx_list):
                    save_csv(reorder_columns(df), OUTPUT_CSV)

                # Checkpoint định kỳ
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
                    "🔖 có KM": stats["has_discount"],
                    "➖ 0%"   : stats["no_discount"],
                }, refresh=True)
                pbar.update(1)

        await browser.close()

    # ── Lưu output cuối ───────────────────────────────────────────────────
    save_csv(reorder_columns(df), OUTPUT_CSV)

    # ── Báo cáo ───────────────────────────────────────────────────────────
    elapsed = time.time() - start
    h = int(elapsed // 3600)
    m = int((elapsed % 3600) // 60)
    s = int(elapsed % 60)
    rate = done_count / elapsed * 60 if elapsed > 0 else 0

    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║         KẾT QUẢ CẬP NHẬT NGUYENCONGPC                   ║")
    print("╠══════════════════════════════════════════════════════════╣")
    print(f"║  🔖 Có giảm giá (tính được %)  : {stats['has_discount']:>6,}               ║")
    print(f"║  ➖ Không KM (fallback 0%)      : {stats['no_discount']:>6,}               ║")
    print(f"║  ⏱️  Thời gian                   : {h:02d}:{m:02d}:{s:02d}             ║")
    print(f"║  🚀 Tốc độ                      : {rate:>6.1f} sp/phút         ║")
    print("╚══════════════════════════════════════════════════════════╝")

    # ── Preview ───────────────────────────────────────────────────────────
    try:
        df_out = pd.read_csv(OUTPUT_CSV, encoding="utf-8-sig")

        print("\n📋 MẪU 5 SẢN PHẨM CÓ GIẢM GIÁ:")
        sample = df_out[df_out[COL_DISC] > 0].head(5)
        if not sample.empty:
            print(
                sample[["product_name", "current_price", COL_ORIG, COL_DISC]]
                .to_string(index=False)
            )
        else:
            print("  (chưa tìm thấy sản phẩm giảm giá nào)")

        disc_count = (df_out[COL_DISC] > 0).sum()
        avg_disc   = df_out.loc[df_out[COL_DISC] > 0, COL_DISC].mean()
        print(f"\n  📊 {disc_count:,}/{len(df_out):,} sản phẩm đang giảm giá")
        if disc_count > 0:
            print(f"  📉 % giảm trung bình : {avg_disc:.1f}%")
        print(f"\n  💾 File output: {OUTPUT_CSV}")

    except Exception as e:
        print(f"  ⚠️  Preview lỗi: {e}")

    if TEST_MODE:
        print("\n💡 Test OK? Đổi TEST_MODE = False rồi chạy lại để xử lý toàn bộ.")
    else:
        print(f"\n✅ Hoàn thành! File output: {OUTPUT_CSV}")


# ═════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    asyncio.run(main())