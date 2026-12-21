# =============================================================================
# FILE 2: HUẤN LUYỆN K-MEANS CLUSTERING & TRỰC QUAN HÓA
# Tên file: 02_kmeans_train.py
# Mục tiêu: Đọc data đã tiền xử lý từ thư mục kmeans\ →
#            Elbow Method → KMeans.fit_predict → gán nhãn tier_label →
#            xuất biểu đồ PNG + CSV kết quả cuối cùng
# Yêu cầu: Đã chạy xong 01_kmeans_preprocessing.py
# =============================================================================

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")                          # Render không cần màn hình
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from pathlib import Path
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
import joblib
import warnings
warnings.filterwarnings("ignore")

# Cài đặt font hỗ trợ tiếng Việt (nếu hệ thống có DejaVu Sans là đủ)
plt.rcParams.update({
    "font.family"      : "DejaVu Sans",
    "axes.titlesize"   : 14,
    "axes.labelsize"   : 12,
    "xtick.labelsize"  : 10,
    "ytick.labelsize"  : 10,
    "figure.dpi"       : 150,
    "savefig.dpi"      : 180,
    "savefig.bbox"     : "tight",
})

# =============================================================================
# CẤU HÌNH ĐƯỜNG DẪN
# =============================================================================

# ── Thư mục chứa output của file 01 (đây cũng là input của file 02) ────────
KMEANS_DIR = Path(r"D:\DACSM\04_model\kmeans")

# ── Đường dẫn các file cụ thể ───────────────────────────────────────────────
LAPTOP_SCALED   = KMEANS_DIR / "laptop_X_scaled.npy"
LAPTOP_RAW      = KMEANS_DIR / "laptop_raw_filled.csv"
LAPTOP_SCALER   = KMEANS_DIR / "laptop_scaler.pkl"

# ── Số cụm K muốn dùng (thay đổi sau khi xem Elbow) ────────────────────────
K_LAPTOP = 4    # Điều chỉnh dựa trên biểu đồ Elbow

# ── Màu sắc đẹp cho từng cụm ────────────────────────────────────────────────
CLUSTER_PALETTE = ["#3B82F6", "#10B981", "#F59E0B", "#EF4444",
                   "#8B5CF6", "#EC4899"]   # Blue, Green, Amber, Red, Violet, Pink

# =============================================================================
# HÀM 1: VẼ ELBOW METHOD + SILHOUETTE SCORE
# =============================================================================

def plot_elbow(X_scaled: np.ndarray,
               k_range: range,
               device_name: str,
               output_dir: Path) -> None:
    """
    Vẽ biểu đồ Elbow (WCSS) và Silhouette Score để chọn K tối ưu.
    
    - WCSS (Within-Cluster Sum of Squares): càng nhỏ càng tốt.
      Điểm "khuỷu tay" (elbow) là K tối ưu.
    - Silhouette Score: càng gần 1 càng tốt, đánh giá tính tách biệt cụm.
    """
    print(f"\n  [1] VẼ ELBOW METHOD cho {device_name.upper()} ...")

    wcss_list  = []
    sil_list   = []

    for k in k_range:
        km = KMeans(n_clusters=k, init="k-means++", n_init=15,
                    max_iter=500, random_state=42)
        labels = km.fit_predict(X_scaled)
        wcss_list.append(km.inertia_)
        # Silhouette cần ít nhất 2 cụm
        sil_score = silhouette_score(X_scaled, labels) if k >= 2 else 0
        sil_list.append(sil_score)
        print(f"     K={k:2d}  │  WCSS={km.inertia_:,.0f}  │  Silhouette={sil_score:.4f}")

    # ── Vẽ đồ thị ────────────────────────────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle(f"Elbow Method & Silhouette Score — {device_name.upper()}",
                 fontsize=15, fontweight="bold", y=1.02)

    # Subplot trái: WCSS (Elbow)
    ax1 = axes[0]
    ks = list(k_range)
    ax1.plot(ks, wcss_list, "o-", color="#3B82F6", linewidth=2.5,
             markersize=8, markerfacecolor="white", markeredgewidth=2)
    ax1.fill_between(ks, wcss_list, alpha=0.1, color="#3B82F6")
    ax1.set_title("Elbow Method (WCSS)", fontweight="bold")
    ax1.set_xlabel("Số cụm K")
    ax1.set_ylabel("WCSS (Within-Cluster Sum of Squares)")
    ax1.set_xticks(ks)
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.spines[["top", "right"]].set_visible(False)

    # Đánh dấu điểm khuỷu (tìm bằng phương pháp tỉ lệ giảm)
    if len(wcss_list) >= 3:
        diffs   = np.diff(wcss_list)
        ratios  = diffs[:-1] / (diffs[1:] + 1e-9)
        elbow_k = ks[1:-1][np.argmax(ratios)]
        ax1.axvline(x=elbow_k, color="#EF4444", linestyle="--",
                    linewidth=1.8, label=f"Elbow tại K={elbow_k}")
        ax1.legend(fontsize=10)

    # Subplot phải: Silhouette Score
    ax2 = axes[1]
    colors_bar = [CLUSTER_PALETTE[i % len(CLUSTER_PALETTE)] for i in range(len(ks))]
    bars = ax2.bar(ks, sil_list, color=colors_bar, edgecolor="white",
                   linewidth=0.8, width=0.6)
    ax2.set_title("Silhouette Score", fontweight="bold")
    ax2.set_xlabel("Số cụm K")
    ax2.set_ylabel("Silhouette Score (cao hơn = tốt hơn)")
    ax2.set_xticks(ks)
    ax2.set_ylim(0, max(sil_list) * 1.15)
    ax2.grid(True, linestyle="--", alpha=0.5, axis="y")
    ax2.spines[["top", "right"]].set_visible(False)

    # Ghi giá trị lên mỗi cột
    for bar, val in zip(bars, sil_list):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.004,
                 f"{val:.3f}", ha="center", va="bottom", fontsize=9, fontweight="bold")

    plt.tight_layout()
    out_path = output_dir / f"{device_name}_01_elbow_silhouette.png"
    plt.savefig(out_path)
    plt.close()
    print(f"  ✓ Lưu biểu đồ Elbow: {out_path}")


# =============================================================================
# HÀM 2: TỰ ĐỘNG GÁN NHÃN TIER LABEL DỰA TRÊN MEAN CỦA TỪNG CỤM
# =============================================================================

def auto_label_clusters(df: pd.DataFrame,
                        cluster_col: str,
                        price_col: str,
                        ram_col: str,
                        device_name: str) -> dict:
    """
    Gán nhãn tier_label dựa trên mean của price_log và ram_gb trong từng cụm.

    Thuật toán:
    1. Tính (price_log_mean + ram_gb_normalized_mean) / 2 → điểm tổng hợp.
    2. Sắp xếp cụm theo điểm tổng hợp từ thấp → cao.
    3. Gán nhãn theo thứ tự: Budget → Van_Phong → Gaming_Mid → Premium.

    Trả về: dict {cluster_id: tier_label}
    """

    LABELS_LAPTOP = ["Budget", "Van_Phong", "Gaming_Mid", "Premium"]
    LABELS_PC     = ["Budget_PC", "Van_Phong_PC", "WorkStation", "Premium_PC"]

    labels_pool = LABELS_LAPTOP if device_name == "laptop" else LABELS_PC

    # Tính mean của từng cụm
    cluster_summary = df.groupby(cluster_col).agg(
        price_mean=(price_col, "mean"),
        ram_mean=(ram_col, "mean"),
        count=(price_col, "count")
    ).reset_index()

    # Tính điểm tổng hợp (chuẩn hóa về [0,1] trước khi cộng)
    p_min, p_max = cluster_summary["price_mean"].min(), cluster_summary["price_mean"].max()
    r_min, r_max = cluster_summary["ram_mean"].min(),   cluster_summary["ram_mean"].max()

    cluster_summary["price_norm"] = (cluster_summary["price_mean"] - p_min) / (p_max - p_min + 1e-9)
    cluster_summary["ram_norm"]   = (cluster_summary["ram_mean"]   - r_min) / (r_max - r_min + 1e-9)
    cluster_summary["score"]      = (cluster_summary["price_norm"] + cluster_summary["ram_norm"]) / 2

    # Sắp xếp từ thấp → cao
    cluster_summary = cluster_summary.sort_values("score").reset_index(drop=True)

    # Ánh xạ cluster_id → tier_label
    n_clusters = len(cluster_summary)
    mapping    = {}
    for rank, row in cluster_summary.iterrows():
        idx   = min(rank, len(labels_pool) - 1)   # đảm bảo không out of range
        label = labels_pool[idx]
        mapping[int(row[cluster_col])] = label
        print(f"     Cluster {int(row[cluster_col]):2d}  "
              f"│ price_mean={row['price_mean']:.4f}  "
              f"│ ram_mean={row['ram_mean']:.1f} GB  "
              f"│ n={int(row['count']):,}  "
              f"→ '{label}'")

    return mapping


# =============================================================================
# HÀM 3: VẼ SCATTER PLOT 2D (PCA) PHÂN CỤM
# =============================================================================

def plot_clusters_pca(X_scaled: np.ndarray,
                      labels: np.ndarray,
                      tier_map: dict,
                      device_name: str,
                      output_dir: Path) -> None:
    """
    Chiếu X_scaled xuống 2D bằng PCA → vẽ Scatter Plot màu sắc theo cụm.
    Mỗi điểm = 1 sản phẩm, màu = cụm phân khúc.
    """
    print(f"\n  [3b] VẼ SCATTER PLOT PCA 2D ...")

    pca  = PCA(n_components=2, random_state=42)
    Xp   = pca.fit_transform(X_scaled)
    var1 = pca.explained_variance_ratio_[0] * 100
    var2 = pca.explained_variance_ratio_[1] * 100

    fig, ax = plt.subplots(figsize=(11, 7))

    unique_clusters = sorted(np.unique(labels))
    for i, cid in enumerate(unique_clusters):
        mask  = labels == cid
        color = CLUSTER_PALETTE[i % len(CLUSTER_PALETTE)]
        label = tier_map.get(cid, f"Cluster {cid}")
        ax.scatter(Xp[mask, 0], Xp[mask, 1],
                   c=color, label=f"[{cid}] {label}  (n={mask.sum():,})",
                   alpha=0.65, s=35, edgecolors="white", linewidths=0.4)

        # Vẽ tâm cụm
        cx, cy = Xp[mask, 0].mean(), Xp[mask, 1].mean()
        ax.scatter(cx, cy, c=color, marker="*", s=350,
                   edgecolors="black", linewidths=1.2, zorder=5)
        ax.annotate(label, (cx, cy),
                    textcoords="offset points", xytext=(8, 8),
                    fontsize=9.5, fontweight="bold",
                    color=color,
                    bbox=dict(boxstyle="round,pad=0.3",
                              facecolor="white", edgecolor=color, alpha=0.85))

    ax.set_title(
        f"Phân cụm khách hàng {device_name.upper()} — K-Means (K={len(unique_clusters)})\n"
        f"Chiếu PCA 2D  [PC1: {var1:.1f}%  +  PC2: {var2:.1f}%  =  {var1+var2:.1f}% phương sai]",
        fontsize=13, fontweight="bold", pad=14
    )
    ax.set_xlabel(f"PC1  ({var1:.1f}% variance)", fontsize=11)
    ax.set_ylabel(f"PC2  ({var2:.1f}% variance)", fontsize=11)
    ax.legend(loc="upper right", fontsize=9.5, framealpha=0.9,
              edgecolor="#cccccc")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines[["top", "right"]].set_visible(False)

    plt.tight_layout()
    out_path = output_dir / f"{device_name}_03_pca_scatter.png"
    plt.savefig(out_path)
    plt.close()
    print(f"  ✓ Lưu biểu đồ PCA Scatter: {out_path}")


# =============================================================================
# HÀM 4: VẼ RADAR CHART (SPIDER) — HỒ SƠ ĐẶC TRƯNG TỪNG CỤM
# =============================================================================

def plot_cluster_radar(df_raw: pd.DataFrame,
                       feature_cols: list,
                       cluster_col: str,
                       tier_map: dict,
                       device_name: str,
                       output_dir: Path) -> None:
    """
    Vẽ Radar Chart thể hiện hồ sơ trung bình của từng phân khúc.
    Giúp báo cáo hiểu ngay từng cụm mạnh/yếu ở đặc trưng nào.
    """
    print(f"\n  [3c] VẼ RADAR CHART hồ sơ cụm ...")

    # Chuẩn hóa mean từng cluster về [0,1] để vẽ radar
    cluster_means = df_raw.groupby(cluster_col)[feature_cols].mean()
    cluster_norm  = (cluster_means - cluster_means.min()) / \
                    (cluster_means.max() - cluster_means.min() + 1e-9)

    categories = feature_cols
    N          = len(categories)
    angles     = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles    += angles[:1]                      # đóng vòng tròn

    fig, ax = plt.subplots(figsize=(9, 9),
                           subplot_kw=dict(polar=True))

    for i, (cid, row) in enumerate(cluster_norm.iterrows()):
        color  = CLUSTER_PALETTE[i % len(CLUSTER_PALETTE)]
        label  = tier_map.get(cid, f"Cluster {cid}")
        values = row.tolist() + row.tolist()[:1]

        ax.plot(angles, values, "o-", color=color,
                linewidth=2.2, label=label)
        ax.fill(angles, values, color=color, alpha=0.12)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=10, fontweight="bold")
    ax.set_yticks([0.25, 0.50, 0.75, 1.00])
    ax.set_yticklabels(["25%", "50%", "75%", "100%"], fontsize=8, color="grey")
    ax.set_title(f"Hồ sơ đặc trưng từng phân khúc — {device_name.upper()}",
                 pad=22, fontsize=13, fontweight="bold")
    ax.legend(loc="upper right", bbox_to_anchor=(1.35, 1.12),
              fontsize=10, framealpha=0.9)
    ax.grid(True, linestyle="--", alpha=0.4)

    plt.tight_layout()
    out_path = output_dir / f"{device_name}_04_radar_profile.png"
    plt.savefig(out_path)
    plt.close()
    print(f"  ✓ Lưu biểu đồ Radar: {out_path}")


# =============================================================================
# HÀM 5: VẼ BOXPLOT GIÁ THỰC THEO TỪNG PHÂN KHÚC
# =============================================================================

def plot_price_boxplot(df_final: pd.DataFrame,
                       price_col: str,
                       tier_col: str,
                       device_name: str,
                       output_dir: Path) -> None:
    """
    Boxplot phân phối giá thực (VNĐ) trong từng phân khúc.
    Dùng để kiểm tra tính hợp lý: Budget phải rẻ hơn Premium.
    """
    print(f"\n  [3d] VẼ BOXPLOT GIÁ THEO PHÂN KHÚC ...")

    # Lấy cột giá thực (price, đơn vị VNĐ)
    if "price" not in df_final.columns:
        print("  [!] Không tìm thấy cột 'price' → bỏ qua boxplot.")
        return

    order = df_final.groupby(tier_col)["price"].median().sort_values().index

    fig, ax = plt.subplots(figsize=(12, 6))
    palette  = {t: CLUSTER_PALETTE[i % len(CLUSTER_PALETTE)]
                for i, t in enumerate(order)}

    sns.boxplot(data=df_final, x=tier_col, y="price",
                order=order,
                hue=tier_col, palette=palette, legend=False,
                width=0.55,
                flierprops=dict(marker="o", markersize=3, alpha=0.4),
                ax=ax)

    # Format trục Y → triệu VNĐ
    ax.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda x, _: f"{x/1e6:.0f} tr"))

    ax.set_title(f"Phân phối giá theo phân khúc — {device_name.upper()}",
                 fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Phân khúc khách hàng (Tier Label)", fontsize=11)
    ax.set_ylabel("Giá (triệu VNĐ)", fontsize=11)
    ax.grid(True, linestyle="--", alpha=0.4, axis="y")
    ax.spines[["top", "right"]].set_visible(False)

    plt.tight_layout()
    out_path = output_dir / f"{device_name}_05_price_boxplot.png"
    plt.savefig(out_path)
    plt.close()
    print(f"  ✓ Lưu biểu đồ Boxplot giá: {out_path}")


# =============================================================================
# HÀM 6: IN BẢNG THỐNG KÊ TỔNG HỢP TỪNG PHÂN KHÚC
# =============================================================================

def print_cluster_summary(df_final: pd.DataFrame,
                           feature_cols: list,
                           tier_col: str) -> None:
    """In bảng summary dễ đọc — mean của từng đặc trưng theo tier."""

    print(f"\n  {'='*70}")
    print(f"  BẢNG THỐNG KÊ TRUNG BÌNH TỪNG PHÂN KHÚC")
    print(f"  {'='*70}")

    cols_show = [c for c in feature_cols if c != "price_log"]
    if "price" in df_final.columns:
        summary = df_final.groupby(tier_col).agg(
            so_luong=(tier_col, "count"),
            gia_trung_binh=("price", lambda x: f"{x.mean()/1e6:.1f} tr"),
            **{c: (c, lambda x: f"{x.mean():.1f}") for c in cols_show}
        )
    else:
        summary = df_final.groupby(tier_col).agg(
            so_luong=(tier_col, "count"),
            price_log_mean=("price_log", lambda x: f"{x.mean():.4f}"),
            **{c: (c, lambda x: f"{x.mean():.1f}") for c in cols_show}
        )

    print(summary.to_string())
    print(f"  {'='*70}")


# =============================================================================
# HÀM CHÍNH: CHẠY TOÀN BỘ PIPELINE K-MEANS CHO LAPTOP
# =============================================================================

def run_kmeans_pipeline(device_name: str,
                        X_scaled_path: Path,
                        raw_csv_path: Path,
                        scaler_path: Path,
                        feature_cols: list,
                        price_col: str,
                        ram_col: str,
                        k_final: int,
                        output_dir: Path) -> None:
    """
    Pipeline K-Means hoàn chỉnh cho 1 thiết bị (laptop hoặc pc).
    """

    print(f"\n{'★'*60}")
    print(f"  K-MEANS PIPELINE: {device_name.upper()}")
    print(f"{'★'*60}")

    # ── Kiểm tra file tồn tại ────────────────────────────────────────────
    for p in [X_scaled_path, raw_csv_path, scaler_path]:
        if not p.exists():
            print(f"  [!] Không tìm thấy: {p}")
            print(f"  [!] Hãy chạy 01_kmeans_preprocessing.py trước!")
            return

    # ── Đọc dữ liệu đã tiền xử lý ────────────────────────────────────────
    X_scaled = np.load(X_scaled_path)
    df_raw   = pd.read_csv(raw_csv_path)
    scaler   = joblib.load(scaler_path)
    print(f"\n  → Đã nạp X_scaled: {X_scaled.shape}")
    print(f"  → Đã nạp df_raw  : {df_raw.shape}")

    # ── BƯỚC 1: Elbow Method ──────────────────────────────────────────────
    k_range = range(2, 10)
    plot_elbow(X_scaled, k_range, device_name, output_dir)

    # ── BƯỚC 2: Huấn luyện K-Means với K tối ưu ──────────────────────────
    print(f"\n  [2] HUẤN LUYỆN K-MEANS với K={k_final} ...")

    km = KMeans(
        n_clusters  = k_final,
        init        = "k-means++",   # Khởi tạo thông minh, tránh hội tụ cục bộ
        n_init      = 20,            # Thử 20 lần khởi tạo khác nhau, lấy best
        max_iter    = 500,           # Tối đa 500 vòng lặp EM
        random_state= 42
    )
    cluster_labels = km.fit_predict(X_scaled)

    # Đánh giá chất lượng phân cụm
    wcss = km.inertia_
    sil  = silhouette_score(X_scaled, cluster_labels)
    print(f"  → WCSS (Inertia)      : {wcss:,.2f}")
    print(f"  → Silhouette Score    : {sil:.4f}  (0.2-0.5: chấp nhận, >0.5: tốt)")
    print(f"  → Phân bố cụm        : {dict(zip(*np.unique(cluster_labels, return_counts=True)))}")

    # Lưu model K-Means
    km_path = output_dir / f"{device_name}_kmeans_model.pkl"
    joblib.dump(km, km_path)
    print(f"  ✓ Lưu K-Means model: {km_path}")

    # ── BƯỚC 3: Gắn nhãn cluster vào DataFrame gốc ───────────────────────
    df_raw["cluster"] = cluster_labels

    # ── BƯỚC 4: Tự động gán tier_label ───────────────────────────────────
    print(f"\n  [3] GÁN NHÃN TIER_LABEL (tự động dựa trên mean)")
    tier_map = auto_label_clusters(
        df          = df_raw,
        cluster_col = "cluster",
        price_col   = price_col,
        ram_col     = ram_col,
        device_name = device_name
    )
    df_raw["tier_label"] = df_raw["cluster"].map(tier_map)

    # ── BƯỚC 5: In bảng tổng hợp ─────────────────────────────────────────
    print_cluster_summary(df_raw, feature_cols, "tier_label")

    # ── BƯỚC 6: Vẽ biểu đồ ───────────────────────────────────────────────
    print(f"\n  [3a] VẼ CÁC BIỂU ĐỒ TRỰC QUAN HÓA ...")
    plot_clusters_pca(X_scaled, cluster_labels, tier_map, device_name, output_dir)
    plot_cluster_radar(df_raw, feature_cols, "cluster", tier_map, device_name, output_dir)
    plot_price_boxplot(df_raw, "price", "tier_label", device_name, output_dir)

    # ── BƯỚC 7: Lưu CSV kết quả cuối cùng ────────────────────────────────
    out_csv = output_dir / f"{device_name}_kmeans_final.csv"
    df_raw.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print(f"\n  ✓ Lưu kết quả cuối: {out_csv}")
    print(f"  → Tổng {len(df_raw):,} sản phẩm đã được gán nhãn phân khúc.\n")


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":

    import matplotlib.ticker                    # Cần cho FuncFormatter trong boxplot

    print("\n" + "★"*60)
    print("  NHÁNH 2 — HUẤN LUYỆN K-MEANS & TRỰC QUAN HÓA")
    print("★"*60)

    # ── LAPTOP ───────────────────────────────────────────────────────────
    LAPTOP_FEATURES = [
        "price_log", "ram_gb", "ssd_gb",
        "weight_kg", "battery_whr", "refresh_hz",
    ]

    run_kmeans_pipeline(
        device_name   = "laptop",
        X_scaled_path = KMEANS_DIR / "laptop_X_scaled.npy",
        raw_csv_path  = KMEANS_DIR / "laptop_raw_filled.csv",
        scaler_path   = KMEANS_DIR / "laptop_scaler.pkl",
        feature_cols  = LAPTOP_FEATURES,
        price_col     = "price_log",
        ram_col       = "ram_gb",
        k_final       = K_LAPTOP,
        output_dir    = KMEANS_DIR,
    )

    # ── PC (bật lên khi có file PC) ──────────────────────────────────────
    PC_FEATURES = [
        "price_log", "ram_gb_pc", "storage_gb_pc", "vram_gb_pc",
    ]

    PC_SCALED  = KMEANS_DIR / "pc_X_scaled.npy"
    PC_RAW_CSV = KMEANS_DIR / "pc_raw_filled.csv"
    PC_SCALER  = KMEANS_DIR / "pc_scaler.pkl"
    K_PC       = 4

    if PC_SCALED.exists():
        run_kmeans_pipeline(
            device_name   = "pc",
            X_scaled_path = PC_SCALED,
            raw_csv_path  = PC_RAW_CSV,
            scaler_path   = PC_SCALER,
            feature_cols  = PC_FEATURES,
            price_col     = "price_log",
            ram_col       = "ram_gb_pc",
            k_final       = K_PC,
            output_dir    = KMEANS_DIR,
        )
    else:
        print("\n  [i] Chưa có file PC → bỏ qua. Chạy 01_preprocessing.py với PC_processed.csv.")

    # ── TÓM TẮT OUTPUT ───────────────────────────────────────────────────
    print("\n" + "="*60)
    print("  TÓM TẮT — TẤT CẢ FILE ĐÃ XUẤT:")
    print(f"  {KMEANS_DIR}")
    print("="*60)
    for f in sorted(KMEANS_DIR.iterdir()):
        size_kb = f.stat().st_size / 1024
        ext     = f.suffix.upper().replace(".", "")
        print(f"  [{ext:>4}]  {f.name:<50} ({size_kb:,.1f} KB)")

    print("\n  HOÀN THÀNH NHÁNH 2 ✓\n")