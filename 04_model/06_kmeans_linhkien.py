"""
==============================================================
05_kmeans_linhkien.py
K-Means Clustering — 10 loại linh kiện PC

MỤC ĐÍCH (KHÔNG phải dự đoán giá):
  → Gán nhãn phân khúc: Budget / Mid / High / Premium
  → Nhãn này được Knapsack / If-Else dùng để lắp ráp PC
    theo ngân sách (VD: "chọn CPU Budget + VGA Mid + RAM High")

TẠI SAO KHÔNG DÙNG ML PHỨC TẠP CHO LINH KIỆN:
  • Giá linh kiện đã minh bạch → không cần model dự đoán
  • Linh kiện có ràng buộc cứng (socket, DDR, PCIe) mà ML
    không xử lý được → phải dùng Hard Constraint / If-Else
  • K-Means đủ để phân tầng giá → tiết kiệm thời gian tối đa

INPUT : D:/DACSM/03_data_train/data_tienxuli/*_features.csv
OUTPUT: D:/DACSM/04_model/clusters/*_clustered.csv  (nhãn tier)
        D:/DACSM/04_model/clusters/figures/         (hình PNG)
==============================================================
"""

import os, warnings
import pandas as pd
import numpy  as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from pathlib import Path
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA

warnings.filterwarnings("ignore")

# ══════════════════════════════════════════════════════════════
#  CẤU HÌNH
# ══════════════════════════════════════════════════════════════
INPUT_DIR  = r"D:\DACSM\03_data_train\data_tienxuli"
OUTPUT_DIR = r"D:\DACSM\04_model\clusters"
FIG_DIR    = os.path.join(OUTPUT_DIR, "figures")
RANDOM_STATE = 42

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(FIG_DIR,    exist_ok=True)

# ── Cấu hình từng linh kiện ───────────────────────────────────
# feat_std: các cột _std đã chuẩn hóa → dùng trực tiếp cho KMeans
# k       : số cụm (3 = Budget/Mid/High, 4 = thêm Premium)
# tier_map: gán nhãn tên cho từng cluster (sau khi sort theo giá)
COMPONENT_CONFIGS = {
    "CPU": {
        "file"    : "CPU_features.csv",
        "feat_std": ["price_std","cores_std","threads_std",
                     "base_ghz_std","boost_ghz_std","tdp_watt_c_std"],
        "k"       : 4,                    # Budget/Entry/Mid/High-End
        "tier_map": {0:"Budget",1:"Entry",2:"Mid-Range",3:"High-End"},
        "color"   : "#378ADD",
    },
    "VGA": {
        "file"    : "VGA_features.csv",
        "feat_std": ["price_std","vram_gb_std","bus_width_bit_std",
                     "tdp_watt_c_std","pcie_ver_std"],
        "k"       : 4,
        "tier_map": {0:"Budget",1:"Entry",2:"Mid-Range",3:"High-End"},
        "color"   : "#1D9E75",
    },
    "RAM": {
        "file"    : "RAM_features.csv",
        "feat_std": ["price_std","capacity_gb_std",
                     "speed_mhz_c_std","ram_type_enc_std"],
        "k"       : 3,
        "tier_map": {0:"Budget",1:"Mid-Range",2:"High-End"},
        "color"   : "#D85A30",
    },
    "Mainboard": {
        "file"    : "MAINBOARD_features.csv",
        "feat_std": ["price_std","ram_gen_std","m2_count_std",
                     "ff_enc_std","has_wifi_std"],
        "k"       : 4,
        "tier_map": {0:"Budget",1:"Entry",2:"Mid-Range",3:"High-End"},
        "color"   : "#7F77DD",
    },
    "SSD_HDD": {
        "file"    : "SSD_HDD_features.csv",
        "feat_std": ["price_std","capacity_gb_std","read_mbs_std",
                     "write_mbs_std","form_factor_enc_std"],
        "k"       : 3,
        "tier_map": {0:"Budget",1:"Mid-Range",2:"High-End"},
        "color"   : "#EF9F27",
    },
    "Nguon": {
        "file"    : "NGUON_features.csv",
        "feat_std": ["price_std","watt_std","efficiency_tier_std",
                     "modular_enc_std","price_per_watt_std"],
        "k"       : 3,
        "tier_map": {0:"Budget",1:"Mid-Range",2:"High-End"},
        "color"   : "#E05C94",
    },
    "Case": {
        "file"    : "CASE_features.csv",
        "feat_std": ["price_std","gpu_mm_std","cooler_mm_std",
                     "case_type_enc_std","has_eatx_std"],
        "k"       : 3,
        "tier_map": {0:"Budget",1:"Mid-Range",2:"High-End"},
        "color"   : "#5BA3C9",
    },
    "Cooler": {
        "file"    : "COOLER_features.csv",
        "feat_std": ["price_std","is_liquid_std","radiator_mm_std"],
        "k"       : 3,
        "tier_map": {0:"Budget (Air)",1:"Mid (Air+)",2:"High (Liquid)"},
        "color"   : "#9B59B6",
    },
    "Fan": {
        "file"    : "FAN_features.csv",
        "feat_std": ["price_std","fan_mm_std","has_argb_std"],
        "k"       : 3,
        "tier_map": {0:"Budget",1:"Mid-Range",2:"Premium ARGB"},
        "color"   : "#2ECC71",
    },
    "Monitor": {
        "file"    : "MONITOR_features.csv",
        "feat_std": ["price_std","size_inch_std","hz_std",
                     "response_ms_std","panel_enc_std","res_enc_std"],
        "k"       : 4,
        "tier_map": {0:"Budget",1:"Office",2:"Gaming",3:"Premium"},
        "color"   : "#E74C3C",
    },
}


# ══════════════════════════════════════════════════════════════
#  ELBOW + SILHOUETTE — tìm K tối ưu (optional, dùng để verify)
# ══════════════════════════════════════════════════════════════
def find_optimal_k(X: np.ndarray, k_range=(2, 7)) -> tuple[list, list]:
    """Trả về (inertias, silhouette_scores) cho K từ k_range."""
    inertias, sil_scores = [], []
    for k in range(k_range[0], k_range[1] + 1):
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE,
                    n_init=10, max_iter=300)
        labels = km.fit_predict(X)
        inertias.append(km.inertia_)
        sil_scores.append(
            silhouette_score(X, labels) if len(set(labels)) > 1 else 0
        )
    return inertias, sil_scores


# ══════════════════════════════════════════════════════════════
#  SORT CLUSTER THEO GIÁ TRUNG BÌNH
#  → cluster có giá thấp nhất = 0 (Budget), cao nhất = k-1
# ══════════════════════════════════════════════════════════════
def sort_clusters_by_price(df: pd.DataFrame,
                           labels: np.ndarray,
                           price_col: str = "price") -> np.ndarray:
    """
    Gán lại nhãn cluster sao cho:
    cluster 0 = nhóm giá THẤP nhất (Budget)
    cluster k-1 = nhóm giá CAO nhất (High-End / Premium)
    """
    temp_df = df[[price_col]].copy()
    temp_df["_cluster"] = labels
    mean_price = temp_df.groupby("_cluster")[price_col].mean().sort_values()
    rank_map   = {old_k: new_k for new_k, old_k in enumerate(mean_price.index)}
    return np.array([rank_map[l] for l in labels])


# ══════════════════════════════════════════════════════════════
#  CORE: Chạy KMeans cho 1 linh kiện
# ══════════════════════════════════════════════════════════════
def run_kmeans_component(comp_name: str, cfg: dict, input_dir: str):
    """
    Đọc file features → KMeans → gán tier_label → trả về df kết quả.
    """
    fpath = os.path.join(input_dir, cfg["file"])
    if not os.path.exists(fpath):
        print(f"  ⚠  File không tồn tại: {fpath}")
        return None

    df      = pd.read_csv(fpath)
    n_rows  = len(df)
    k       = cfg["k"]

    # Lấy đúng các cột _std có trong file
    feat_use = [f for f in cfg["feat_std"] if f in df.columns]
    if not feat_use:
        print(f"  ⚠  Không tìm thấy cột _std trong {cfg['file']}")
        return None

    X = df[feat_use].fillna(0).values

    # KMeans
    km     = KMeans(n_clusters=k, random_state=RANDOM_STATE,
                    n_init=10, max_iter=500)
    labels = km.fit_predict(X)

    # Sắp xếp cluster theo giá trung bình
    if "price" in df.columns:
        labels = sort_clusters_by_price(df, labels)

    # Silhouette
    sil = silhouette_score(X, labels) if len(set(labels)) > 1 else 0.0

    # Gán nhãn tier
    df["cluster"]    = labels
    df["tier_label"] = df["cluster"].map(cfg["tier_map"])

    # Stats
    stats = df.groupby(["cluster", "tier_label"]).agg(
        count=("price", "count"),
        price_min=("price", "min"),
        price_mean=("price", "mean"),
        price_max=("price", "max"),
    ).reset_index()

    print(f"\n  {'─'*58}")
    print(f"  [{comp_name}]  n={n_rows}  K={k}  "
          f"Silhouette={sil:.3f}  Features: {feat_use}")
    print(stats.to_string(index=False))

    return df, stats, X, labels, sil, feat_use


# ══════════════════════════════════════════════════════════════
#  HÌNH — Dashboard 1 linh kiện (2×2 subplot)
# ══════════════════════════════════════════════════════════════
def plot_component(comp_name: str, df: pd.DataFrame,
                   stats: pd.DataFrame, X: np.ndarray,
                   labels: np.ndarray, sil: float,
                   feat_use: list, cfg: dict,
                   save_path: str):
    k      = cfg["k"]
    color  = cfg["color"]
    tmap   = cfg["tier_map"]

    PALETTE = ["#4285F4","#34A853","#FBBC04","#EA4335",
               "#9C27B0","#FF9800","#00BCD4"]
    clrs   = PALETTE[:k]

    fig = plt.figure(figsize=(14, 10))
    fig.suptitle(f"K-Means Clustering — {comp_name}  "
                 f"(K={k}, Silhouette={sil:.3f})",
                 fontsize=14, fontweight="bold")

    gs = gridspec.GridSpec(2, 2, figure=fig,
                           hspace=0.38, wspace=0.35)

    # ── Subplot 1: PCA scatter ─────────────────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    if X.shape[1] >= 2:
        n_comp = min(2, X.shape[1])
        pca    = PCA(n_components=2, random_state=RANDOM_STATE)
        X2d    = pca.fit_transform(X)
        for ci in range(k):
            mask = labels == ci
            ax1.scatter(X2d[mask, 0], X2d[mask, 1],
                        c=clrs[ci], label=tmap[ci],
                        alpha=0.55, s=18, edgecolors="none")
        ax1.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]*100:.1f}%)",
                       fontsize=9)
        ax1.set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]*100:.1f}%)",
                       fontsize=9)
    ax1.set_title("PCA — Phân bố cụm (2D)", fontsize=10, fontweight="bold")
    ax1.legend(fontsize=8, markerscale=1.5)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # ── Subplot 2: Box plot giá theo cụm ──────────────────────
    ax2 = fig.add_subplot(gs[0, 1])
    data_box   = [df[df["cluster"] == ci]["price"].values / 1e6
                  for ci in range(k)]
    bp = ax2.boxplot(data_box, patch_artist=True,
                     medianprops={"color":"black","lw":2})
    for patch, c in zip(bp["boxes"], clrs):
        patch.set_facecolor(c)
        patch.set_alpha(0.7)
    ax2.set_xticklabels([tmap[ci] for ci in range(k)],
                        fontsize=8, rotation=12)
    ax2.set_ylabel("Giá (triệu VNĐ)", fontsize=9)
    ax2.set_title("Phân phối giá theo phân khúc", fontsize=10, fontweight="bold")
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    ax2.yaxis.grid(True, alpha=0.3, ls="--"); ax2.set_axisbelow(True)

    # ── Subplot 3: Bar — số sản phẩm ──────────────────────────
    ax3 = fig.add_subplot(gs[1, 0])
    bars = ax3.bar(
        [tmap[ci] for ci in range(k)],
        [stats[stats["cluster"] == ci]["count"].values[0]
         if ci in stats["cluster"].values else 0 for ci in range(k)],
        color=clrs, alpha=0.85, edgecolor="none",
    )
    for bar in bars:
        h = bar.get_height()
        ax3.text(bar.get_x() + bar.get_width()/2, h + 1,
                 f"{int(h)}", ha="center", va="bottom", fontsize=9,
                 fontweight="bold")
    ax3.set_ylabel("Số sản phẩm", fontsize=9)
    ax3.set_title("Số sản phẩm mỗi phân khúc", fontsize=10, fontweight="bold")
    ax3.tick_params(axis="x", rotation=12)
    ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)
    ax3.yaxis.grid(True, alpha=0.3, ls="--"); ax3.set_axisbelow(True)

    # ── Subplot 4: Bảng giá trung bình ────────────────────────
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.axis("off")
    tbl_data = []
    for _, row in stats.iterrows():
        tbl_data.append([
            row["tier_label"],
            f"{int(row['count']):,}",
            f"{row['price_min']/1e6:.1f}M",
            f"{row['price_mean']/1e6:.1f}M",
            f"{row['price_max']/1e6:.1f}M",
        ])
    tbl = ax4.table(
        cellText=tbl_data,
        colLabels=["Phân khúc","Số SP","Min(M₫)","Mean(M₫)","Max(M₫)"],
        cellLoc="center", loc="center",
    )
    tbl.auto_set_font_size(False); tbl.set_fontsize(9.5); tbl.scale(1, 1.8)
    for j in range(5):
        tbl[0, j].set_facecolor(color)
        tbl[0, j].set_text_props(color="white", fontweight="bold")
    for i in range(1, len(tbl_data) + 1):
        for j in range(5):
            tbl[i, j].set_facecolor("#F0F4FF" if i % 2 == 0 else "white")
    ax4.set_title("Bảng tổng hợp phân khúc", fontsize=10, fontweight="bold", pad=12)

    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✓ Hình: {Path(save_path).name}")


# ══════════════════════════════════════════════════════════════
#  HÌNH TỔNG HỢP — Silhouette + Cluster count tất cả linh kiện
# ══════════════════════════════════════════════════════════════
def plot_summary(all_results: dict, save_path: str):
    """So sánh Silhouette Score của 10 linh kiện trên 1 hình."""
    names = list(all_results.keys())
    sils  = [all_results[n]["sil"]    for n in names]
    ks    = [all_results[n]["k"]      for n in names]
    sizes = [all_results[n]["n_rows"] for n in names]
    clrs  = [COMPONENT_CONFIGS[n]["color"] for n in names]

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("K-Means Clustering — Tổng hợp 10 linh kiện PC",
                 fontsize=14, fontweight="bold")

    # Silhouette
    ax = axes[0]
    bars = ax.barh(names[::-1], [sils[names.index(n)] for n in names[::-1]],
                   color=[clrs[names.index(n)] for n in names[::-1]],
                   alpha=0.85, edgecolor="none")
    ax.axvline(0.4, color="#D85A30", ls="--", lw=1.5, label="Ngưỡng tốt 0.4")
    ax.axvline(0.6, color="#1D9E75", ls=":",  lw=1.5, label="Ngưỡng xuất sắc 0.6")
    for bar, v in zip(bars, [sils[names.index(n)] for n in names[::-1]]):
        ax.text(bar.get_width() + 0.005, bar.get_y() + bar.get_height()/2,
                f"{v:.3f}", va="center", fontsize=9, fontweight="bold")
    ax.set_xlabel("Silhouette Score", fontsize=10)
    ax.set_title("Chất lượng phân cụm (Silhouette)", fontsize=11, fontweight="bold")
    ax.legend(fontsize=9)
    ax.set_xlim(0, 1.05)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.xaxis.grid(True, alpha=0.3, ls="--"); ax.set_axisbelow(True)

    # N sản phẩm × K
    ax = axes[1]
    x  = np.arange(len(names))
    w  = 0.4
    b1 = ax.bar(x - w/2, sizes, w, color=clrs, alpha=0.7,
                label="Số sản phẩm", edgecolor="none")
    ax2_twin = ax.twinx()
    ax2_twin.bar(x + w/2, ks, w, color=clrs, alpha=0.4,
                 label="Số cụm K", edgecolor="none")
    ax.set_xticks(x); ax.set_xticklabels(names, rotation=20, fontsize=9, ha="right")
    ax.set_ylabel("Số sản phẩm", fontsize=10)
    ax2_twin.set_ylabel("Số cụm K", fontsize=10)
    ax.set_title("Số sản phẩm & Số cụm K", fontsize=11, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax2_twin.spines["top"].set_visible(False)
    ax.yaxis.grid(True, alpha=0.3, ls="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"\n  ✓ Hình tổng hợp: {Path(save_path).name}")


# ══════════════════════════════════════════════════════════════
#  HÌNH ELBOW + SILHOUETTE — verify K tối ưu
# ══════════════════════════════════════════════════════════════
def plot_elbow_all(all_results: dict, save_path: str):
    """Vẽ Elbow + Silhouette cho tất cả linh kiện."""
    n_comp  = len(all_results)
    n_cols  = 5
    n_rows  = (n_comp + n_cols - 1) // n_cols
    k_range = range(2, 7)

    fig, axes = plt.subplots(n_rows * 2, n_cols,
                             figsize=(n_cols * 3.5, n_rows * 5))
    fig.suptitle("Elbow Method & Silhouette — Xác nhận K tối ưu",
                 fontsize=13, fontweight="bold")

    for idx, (comp_name, res) in enumerate(all_results.items()):
        row_iner = (idx // n_cols) * 2
        row_sil  = row_iner + 1
        col      = idx % n_cols

        color = COMPONENT_CONFIGS[comp_name]["color"]

        # Elbow
        ax_e = axes[row_iner][col] if n_rows > 1 else axes[0][col]
        ax_e.plot(list(k_range), res["inertias"], "o-",
                  color=color, lw=2, ms=6)
        ax_e.axvline(COMPONENT_CONFIGS[comp_name]["k"],
                     color="red", ls="--", lw=1.2, alpha=0.7)
        ax_e.set_title(comp_name, fontsize=9.5, fontweight="bold")
        ax_e.set_xlabel("K", fontsize=8); ax_e.set_ylabel("Inertia", fontsize=8)
        ax_e.tick_params(labelsize=7)
        ax_e.spines["top"].set_visible(False); ax_e.spines["right"].set_visible(False)

        # Silhouette
        ax_s = axes[row_sil][col] if n_rows > 1 else axes[1][col]
        ax_s.plot(list(k_range), res["sil_all"], "s--",
                  color=color, lw=2, ms=6)
        ax_s.axvline(COMPONENT_CONFIGS[comp_name]["k"],
                     color="red", ls="--", lw=1.2, alpha=0.7)
        ax_s.axhline(0.4, color="gray", ls=":", lw=1)
        ax_s.set_xlabel("K", fontsize=8); ax_s.set_ylabel("Silhouette", fontsize=8)
        ax_s.set_ylim(0, 1)
        ax_s.tick_params(labelsize=7)
        ax_s.spines["top"].set_visible(False); ax_s.spines["right"].set_visible(False)

    # Ẩn axes thừa
    for idx in range(n_comp, n_rows * n_cols):
        axes[(idx // n_cols) * 2][idx % n_cols].set_visible(False)
        axes[(idx // n_cols) * 2 + 1][idx % n_cols].set_visible(False)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  ✓ Elbow plot: {Path(save_path).name}")


# ══════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 62)
    print("  K-Means — Phân tầng 10 linh kiện PC")
    print(f"  Input : {INPUT_DIR}")
    print(f"  Output: {OUTPUT_DIR}")
    print("=" * 62)

    all_results = {}

    for comp_name, cfg in COMPONENT_CONFIGS.items():
        result = run_kmeans_component(comp_name, cfg, INPUT_DIR)
        if result is None:
            continue

        df, stats, X, labels, sil, feat_use = result

        # Elbow + Silhouette để verify K
        inertias, sil_all = find_optimal_k(X, k_range=(2, 6))

        all_results[comp_name] = {
            "sil"      : sil,
            "k"        : cfg["k"],
            "n_rows"   : len(df),
            "inertias" : inertias,
            "sil_all"  : sil_all,
        }

        # Lưu CSV clustered
        out_csv = os.path.join(OUTPUT_DIR,
                               cfg["file"].replace("_features", "_clustered"))
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")

        # Hình dashboard
        plot_component(
            comp_name, df, stats, X, labels, sil, feat_use, cfg,
            os.path.join(FIG_DIR, f"kmeans_{comp_name.lower()}.png"),
        )

    # Hình tổng hợp
    if all_results:
        plot_summary(all_results,
            os.path.join(FIG_DIR, "kmeans_fig_summary.png"))
        plot_elbow_all(all_results,
            os.path.join(FIG_DIR, "kmeans_fig_elbow_all.png"))

    # ── Báo cáo cuối ─────────────────────────────────────────
    print(f"\n{'═'*62}")
    print(f"  {'LINH KIỆN':<14} {'K':>3}  {'SILHOUETTE':>10}  "
          f"{'SẢN PHẨM':>10}  {'CHẤT LƯỢNG'}")
    print(f"{'─'*62}")
    for name, res in all_results.items():
        sil   = res["sil"]
        qual  = "✔ Tốt" if sil >= 0.4 else ("⚠ Trung bình" if sil >= 0.25 else "✗ Xem lại")
        print(f"  {name:<14} {res['k']:>3}  {sil:>10.3f}  "
              f"{res['n_rows']:>10,}  {qual}")
    print(f"{'═'*62}")
    print(f"\n  ✅  HOÀN TẤT — File clustered + hình → {OUTPUT_DIR}")
    print(f"\n  📌  BƯỚC TIẾP THEO:")
    print(f"      1. Dùng tier_label (Budget/Mid/High) cho Knapsack")
    print(f"      2. Hard Constraint: CPU.socket == Mainboard.socket")
    print(f"                          RAM.ram_type_c == Mainboard.ram_gen")
    print(f"      3. Budget Optimization: pick tier theo ngân sách user")
    print(f"{'═'*62}\n")
