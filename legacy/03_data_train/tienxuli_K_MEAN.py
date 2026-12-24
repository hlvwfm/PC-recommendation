# =============================================================================
# FILE 1: TIỀN XỬ LÝ DỮ LIỆU CHUYÊN BIỆT CHO K-MEANS
# Tên file: 01_kmeans_preprocessing.py
# Mục tiêu: Đọc LAPTOP_processed.csv → lọc đặc trưng liên tục →
#            xử lý missing (-1) → chuẩn hóa StandardScaler →
#            lưu ra thư mục D:\DACSM\04_model\kmeans\
# =============================================================================

import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.preprocessing import StandardScaler
import joblib
import warnings
warnings.filterwarnings("ignore")

# =============================================================================
# CẤU HÌNH ĐƯỜNG DẪN
# =============================================================================

# ── Đường dẫn đầu vào ──────────────────────────────────────────────────────
INPUT_DIR  = Path(r"D:\DACSM\03_data_train\data_tienxuli")
LAPTOP_RAW = INPUT_DIR / "LAPTOP_processed.csv"
PC_RAW     = INPUT_DIR / "PC_processed.csv"

# ── Đường dẫn đầu ra ───────────────────────────────────────────────────────
OUTPUT_DIR = Path(r"D:\DACSM\04_model\kmeans")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)   # Tạo thư mục nếu chưa có

# =============================================================================
# CẤU HÌNH CÁC CỘT ĐẶC TRƯNG CHO K-MEANS
# Quy tắc chọn: CHỈ lấy biến số liên tục thực sự, có ý nghĩa vật lý/kinh tế.
# KHÔNG đưa Label Encoding (brand_enc, cpu_series_enc, ...) vào vì các cột
# này chỉ là ID danh mục, khoảng cách Euclidean giữa chúng vô nghĩa.
# =============================================================================

LAPTOP_FEATURES = [
    "price_log",    # Giá (log-scale) → đại diện phân khúc kinh tế
    "ram_gb",       # RAM  → phản ánh hiệu năng xử lý đa nhiệm
    "ssd_gb",       # SSD  → dung lượng lưu trữ
    "weight_kg",    # Trọng lượng → di động vs. desktop-replacement
    "battery_whr",  # Pin (Wh) → thời lượng sử dụng
    "refresh_hz",   # Tần số quét → gaming vs. văn phòng
]

PC_FEATURES = [
    "price_log",        # Giá (log-scale)
    "ram_gb_pc",        # RAM PC
    "storage_gb_pc",    # Dung lượng lưu trữ
    "vram_gb_pc",       # VRAM card đồ họa → phân biệt gaming/workstation
]

# =============================================================================
# HÀM TIỀN XỬ LÝ DÙNG CHUNG CHO CẢ LAPTOP VÀ PC
# =============================================================================

def preprocess_for_kmeans(csv_path: Path,
                           feature_cols: list,
                           device_name: str) -> tuple:
    """
    Đọc file CSV thô → chọn đặc trưng → xử lý missing (-1) → StandardScaler.

    Parameters
    ----------
    csv_path    : đường dẫn file CSV đầu vào
    feature_cols: danh sách cột đặc trưng liên tục cần giữ lại
    device_name : 'laptop' hoặc 'pc' (dùng để đặt tên file đầu ra)

    Returns
    -------
    df_raw_selected : DataFrame gốc (chưa scale) với chỉ các cột đặc trưng
                      + toàn bộ cột còn lại của file gốc (để tra cứu sau)
    X_scaled        : numpy array đã StandardScaler, sẵn sàng đưa vào K-Means
    scaler          : đối tượng StandardScaler đã fit (lưu để inverse_transform)
    """

    print(f"\n{'='*60}")
    print(f"  [1] ĐỌC DỮ LIỆU: {csv_path.name}")
    print(f"{'='*60}")

    # ── Bước 1: Đọc file CSV ──────────────────────────────────────────────
    df = pd.read_csv(csv_path)
    print(f"  → Shape gốc: {df.shape[0]:,} dòng × {df.shape[1]} cột")

    # ── Bước 2: Kiểm tra cột tồn tại ─────────────────────────────────────
    missing_cols = [c for c in feature_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Các cột sau KHÔNG tồn tại trong {csv_path.name}: {missing_cols}\n"
            f"Cột hiện có: {list(df.columns)}"
        )

    # ── Bước 3: Lấy subset đặc trưng cho K-Means ─────────────────────────
    df_feat = df[feature_cols].copy()
    print(f"\n  [2] CỘT ĐẶC TRƯNG ĐÃ CHỌN: {feature_cols}")
    print(f"  → {len(feature_cols)} cột liên tục (đã loại bỏ mọi Label Encoding)")

    # ── Bước 4: XỬ LÝ MISSING VALUE (-1) ────────────────────────────────
    #   Nguyên tắc: thay -1 bằng MEDIAN của cột đó (tính trên phần non-(-1))
    #   VÌ SAO dùng median thay mean? → Median bền vững với outlier hơn.
    print(f"\n  [3] XỬ LÝ GIÁ TRỊ KHUYẾT (-1 → Median)")
    print(f"  {'Cột':<20} {'Số ô bị -1':>12} {'Median thay thế':>18}")
    print(f"  {'-'*52}")

    for col in feature_cols:
        mask_neg1 = df_feat[col] == -1
        n_missing  = mask_neg1.sum()

        if n_missing > 0:
            # Tính median CHỈ trên các giá trị không phải -1
            valid_median = df_feat.loc[~mask_neg1, col].median()
            df_feat.loc[mask_neg1, col] = valid_median
            print(f"  {col:<20} {n_missing:>12,} {valid_median:>18.4f}")
        else:
            print(f"  {col:<20} {'0':>12}  {'(không có missing)':>18}")

    # Kiểm tra lại: đảm bảo không còn -1 hay NaN
    remaining_neg1 = (df_feat == -1).sum().sum()
    remaining_nan  = df_feat.isna().sum().sum()
    assert remaining_neg1 == 0, "CRITICAL: Vẫn còn giá trị -1 sau xử lý!"
    assert remaining_nan  == 0, "CRITICAL: Vẫn còn NaN sau xử lý!"
    print(f"\n  ✓ Không còn giá trị -1 hay NaN nào (đã kiểm tra).")

    # ── Bước 5: CHUẨN HÓA STANDARDSCALER ────────────────────────────────
    #   Mục đích: đưa tất cả cột về cùng thang đo (μ=0, σ=1)
    #   để khoảng cách Euclidean trong K-Means không bị chi phối
    #   bởi cột có giá trị lớn (ví dụ ssd_gb ~ 512000 vs weight_kg ~ 2.0)
    print(f"\n  [4] CHUẨN HÓA DỮ LIỆU (StandardScaler)")

    scaler   = StandardScaler()
    X_scaled = scaler.fit_transform(df_feat)

    print(f"  → Đã fit StandardScaler trên {X_scaled.shape[0]:,} mẫu, {X_scaled.shape[1]} đặc trưng")
    print(f"  → Mean sau scale  : {X_scaled.mean(axis=0).round(6)} (≈ 0)")
    print(f"  → Std  sau scale  : {X_scaled.std(axis=0).round(6)}  (≈ 1)")

    # ── Bước 6: GẮN LẠI VỚI DATAFRAME GỐC (giá trị đọc được) ───────────
    #   df_raw_selected: chứa giá trị GỐC (chưa scale) + các cột định danh
    #   để sau khi K-Means gán nhãn, con người vẫn đọc được số thực
    df_raw_selected = df.copy()   # giữ nguyên toàn bộ cột gốc (kể cả product_name)

    # Ghi đè lại cột đặc trưng bằng phiên bản đã xử lý missing
    # (để df_raw_selected nhất quán với X_scaled về việc đã điền median)
    for col in feature_cols:
        df_raw_selected[col] = df_feat[col].values

    # ── Bước 7: LƯU FILE ─────────────────────────────────────────────────
    print(f"\n  [5] LƯU KẾT QUẢ")

    # 7a. Lưu dữ liệu đặc trưng đã xử lý missing (chưa scale) → CSV
    feat_csv_path = OUTPUT_DIR / f"{device_name}_kmeans_features.csv"
    df_feat.to_csv(feat_csv_path, index=False, encoding="utf-8-sig")
    print(f"  ✓ Đặc trưng đã xử lý missing : {feat_csv_path}")

    # 7b. Lưu numpy array đã scale → .npy  (đưa thẳng vào K-Means)
    scaled_npy_path = OUTPUT_DIR / f"{device_name}_X_scaled.npy"
    np.save(scaled_npy_path, X_scaled)
    print(f"  ✓ X_scaled (numpy array)      : {scaled_npy_path}")

    # 7c. Lưu đối tượng scaler → .pkl  (dùng để inverse_transform sau)
    scaler_path = OUTPUT_DIR / f"{device_name}_scaler.pkl"
    joblib.dump(scaler, scaler_path)
    print(f"  ✓ StandardScaler object       : {scaler_path}")

    # 7d. Lưu DataFrame gốc đã điền median → CSV (dùng ở file K-Means)
    raw_csv_path = OUTPUT_DIR / f"{device_name}_raw_filled.csv"
    df_raw_selected.to_csv(raw_csv_path, index=False, encoding="utf-8-sig")
    print(f"  ✓ DataFrame gốc (filled)      : {raw_csv_path}")

    print(f"\n  → Tiền xử lý {device_name.upper()} HOÀN THÀNH!\n")
    return df_raw_selected, X_scaled, scaler


# =============================================================================
# MAIN: CHẠY TIỀN XỬ LÝ CHO LAPTOP (và PC nếu có file)
# =============================================================================

if __name__ == "__main__":

    print("\n" + "★"*60)
    print("  NHÁNH 2 — TIỀN XỬ LÝ DỮ LIỆU CHO K-MEANS CLUSTERING")
    print("★"*60)

    # ── LAPTOP ───────────────────────────────────────────────────────────
    if LAPTOP_RAW.exists():
        df_laptop, X_laptop, scaler_laptop = preprocess_for_kmeans(
            csv_path    = LAPTOP_RAW,
            feature_cols= LAPTOP_FEATURES,
            device_name = "laptop"
        )
    else:
        print(f"  [!] Không tìm thấy: {LAPTOP_RAW}")

    # ── PC ───────────────────────────────────────────────────────────────
    if PC_RAW.exists():
        df_pc, X_pc, scaler_pc = preprocess_for_kmeans(
            csv_path    = PC_RAW,
            feature_cols= PC_FEATURES,
            device_name = "pc"
        )
    else:
        print(f"  [!] Không tìm thấy: {PC_RAW}  →  Bỏ qua PC.")

    # ── TÓM TẮT KẾT QUẢ ─────────────────────────────────────────────────
    print("\n" + "="*60)
    print("  TÓM TẮT — CÁC FILE ĐÃ XUẤT VÀO:")
    print(f"  {OUTPUT_DIR}")
    print("="*60)
    for f in sorted(OUTPUT_DIR.iterdir()):
        size_kb = f.stat().st_size / 1024
        print(f"  ✓ {f.name:<45} ({size_kb:,.1f} KB)")

    print("\n  → Chạy tiếp file '02_kmeans_train.py' để thực hiện K-Means!\n")