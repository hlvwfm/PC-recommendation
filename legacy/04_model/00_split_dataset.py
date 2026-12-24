"""
==============================================================
00_split_dataset.py
Phân chia tập dữ liệu LAPTOP & PC theo 3 chiến lược:
  A) 80 / 20        (train / test)
  B) 80 / 10 / 10   (train / val / test)
  C) 70 / 15 / 15   (train / val / test)
  D) 70 / 30        (train / test)
Kết quả lưu vào: D:/DACSM/04_TRAINED_MODELS/splits/
==============================================================
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from sklearn.model_selection import train_test_split

# ── Cấu hình đường dẫn ─────────────────────────────────────────────────────
DATA_DIR   = "D:\\DACSM\\03_data_train\\data_tienxuli"           # Thư mục chứa file CSV đã xử lý
OUTPUT_DIR = "D:\\DACSM\\04_model\\splits"
RANDOM_STATE = 42

LAPTOP_PATH = f"{DATA_DIR}\\LAPTOP_processed.csv"
PC_PATH     = f"{DATA_DIR}\\PC_processed.csv"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Features ────────────────────────────────────────────────────────────────
FEAT_LAPTOP = [
    "ram_gb", "ssd_gb", "screen_size", "refresh_hz", "weight_kg",
    "battery_whr", "cpu_gen", "wifi_gen", "brand_enc", "cpu_brand_enc",
    "cpu_series_enc", "vga_type_enc", "vga_brand_enc", "vga_tier_enc",
    "loai_ram_clean_enc", "screen_res_enc", "panel_type_enc"
]
FEAT_PC = [
    "ram_gb_pc", "storage_gb_pc", "cpu_gen_pc", "vram_gb_pc",
    "brand_enc", "cpu_brand_pc_enc", "cpu_series_pc_enc",
    "gpu_brand_pc_enc", "gpu_tier_pc_enc"
]
TARGET     = "price_log"
STRAT_L    = "price_tier_ord"
STRAT_P    = "pc_segment_enc"

# ── Màu sắc ─────────────────────────────────────────────────────────────────
PALETTE = {
    "train": "#378ADD",
    "val"  : "#EF9F27",
    "test" : "#D85A30",
}
SPLIT_NAMES = {
    "A": "80/20",
    "B": "80/10/10",
    "C": "70/15/15",
    "D": "70/30",
}

# ═══════════════════════════════════════════════════════════════════════════
# HÀM PHÂN CHIA
# ═══════════════════════════════════════════════════════════════════════════

def split_AB(X, y, strat, test_size, random_state=RANDOM_STATE):
    """2-way split: train / test"""
    X_tr, X_te, y_tr, y_te, s_tr, s_te = train_test_split(
        X, y, strat, test_size=test_size,
        random_state=random_state, stratify=strat
    )
    return {"train": (X_tr, y_tr), "test": (X_te, y_te)}


def split_3way(X, y, strat, val_size, test_size, random_state=RANDOM_STATE):
    """3-way split: train / val / test"""
    # Bước 1: tách test ra khỏi phần còn lại
    X_tmp, X_te, y_tmp, y_te, s_tmp, _ = train_test_split(
        X, y, strat, test_size=test_size,
        random_state=random_state, stratify=strat
    )
    # Bước 2: tách val từ phần còn lại
    # val_size thực tế = val_size / (1 - test_size)
    val_ratio = val_size / (1 - test_size)
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_tmp, y_tmp, test_size=val_ratio,
        random_state=random_state, stratify=s_tmp
    )
    return {"train": (X_tr, y_tr), "val": (X_val, y_val), "test": (X_te, y_te)}


def get_all_splits(X, y, strat):
    return {
        "A": split_AB   (X, y, strat, test_size=0.20),
        "B": split_3way (X, y, strat, val_size=0.10, test_size=0.10),
        "C": split_3way (X, y, strat, val_size=0.15, test_size=0.15),
        "D": split_AB   (X, y, strat, test_size=0.30),
    }


# ═══════════════════════════════════════════════════════════════════════════
# LOAD DATA
# ═══════════════════════════════════════════════════════════════════════════

print("=" * 60)
print("  PHÂN CHIA TẬP DỮ LIỆU — LAPTOP & PC")
print("=" * 60)

laptop = pd.read_csv(LAPTOP_PATH)
pc     = pd.read_csv(PC_PATH)

Xl = laptop[FEAT_LAPTOP].fillna(0)
yl = laptop[TARGET]
sl = laptop[STRAT_L]

Xp = pc[FEAT_PC].fillna(0)
yp = pc[TARGET]
sp = pc[STRAT_P]

laptop_splits = get_all_splits(Xl, yl, sl)
pc_splits     = get_all_splits(Xp, yp, sp)


# ═══════════════════════════════════════════════════════════════════════════
# LƯU CSV
# ═══════════════════════════════════════════════════════════════════════════

def save_splits(splits, prefix, feat_cols):
    for key, s in splits.items():
        name = SPLIT_NAMES[key].replace("/", "_")
        for subset, (X_part, y_part) in s.items():
            df_out = X_part.copy()
            df_out[TARGET] = y_part.values
            path = os.path.join(OUTPUT_DIR, f"{prefix}_split{name}_{subset}.csv")
            df_out.to_csv(path, index=False)
    print(f"  ✓ Đã lưu {prefix} splits → {OUTPUT_DIR}")

save_splits(laptop_splits, "laptop", FEAT_LAPTOP)
save_splits(pc_splits,     "pc",     FEAT_PC)


# ═══════════════════════════════════════════════════════════════════════════
# IN BẢNG TÓM TẮT
# ═══════════════════════════════════════════════════════════════════════════

def print_summary(splits, dataset_name, total):
    print(f"\n{'─'*50}")
    print(f"  {dataset_name}  (tổng: {total} mẫu)")
    print(f"{'─'*50}")
    print(f"  {'Chiến lược':<12} {'Tập':<8} {'Mẫu':>6} {'%':>7}")
    print(f"  {'-'*35}")
    for key, s in splits.items():
        label = SPLIT_NAMES[key]
        for subset, (X_part, _) in s.items():
            n   = len(X_part)
            pct = n / total * 100
            print(f"  {label:<12} {subset:<8} {n:>6}   {pct:>5.1f}%")

print_summary(laptop_splits, "LAPTOP", len(Xl))
print_summary(pc_splits,     "PC",     len(Xp))


# ═══════════════════════════════════════════════════════════════════════════
# VẼ HÌNH 1 — SỐ MẪU MỖI TẬP (stacked bar)
# ═══════════════════════════════════════════════════════════════════════════

fig1, axes1 = plt.subplots(1, 2, figsize=(14, 5))
fig1.suptitle("Phân chia tập dữ liệu — Số mẫu theo chiến lược", fontsize=14, fontweight="bold", y=1.01)

for ax, (splits, ds_name, total) in zip(
    axes1,
    [(laptop_splits, "LAPTOP", len(Xl)), (pc_splits, "PC", len(Xp))]
):
    strategy_labels = list(SPLIT_NAMES.values())
    split_keys      = list(SPLIT_NAMES.keys())
    all_subsets     = ["train", "val", "test"]

    counts = {sub: [] for sub in all_subsets}
    for key in split_keys:
        s = splits[key]
        for sub in all_subsets:
            if sub in s:
                counts[sub].append(len(s[sub][0]))
            else:
                counts[sub].append(0)

    x = np.arange(len(strategy_labels))
    bar_w = 0.55
    bottoms = np.zeros(len(strategy_labels))

    for sub in all_subsets:
        vals = np.array(counts[sub])
        bars = ax.bar(x, vals, bar_w, bottom=bottoms,
                      label=sub.capitalize(), color=PALETTE[sub], alpha=0.9)
        # Ghi số lên bar
        for rect, v, b in zip(bars, vals, bottoms):
            if v > 0:
                ax.text(rect.get_x() + rect.get_width() / 2,
                        b + v / 2, f"{v}", ha="center", va="center",
                        fontsize=9, fontweight="bold", color="white")
        bottoms += vals

    ax.set_title(ds_name, fontsize=12, fontweight="bold", pad=8)
    ax.set_xticks(x)
    ax.set_xticklabels(strategy_labels, fontsize=10)
    ax.set_ylabel("Số mẫu", fontsize=10)
    ax.set_ylim(0, total * 1.12)
    ax.legend(loc="upper right", fontsize=9)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.yaxis.grid(True, alpha=0.3, linestyle="--")
    ax.set_axisbelow(True)

plt.tight_layout()
path1 = os.path.join(OUTPUT_DIR, "fig1_split_counts.png")
plt.savefig(path1, dpi=150, bbox_inches="tight")
plt.show()
print(f"\n  ✓ Đã lưu: {path1}")


# ═══════════════════════════════════════════════════════════════════════════
# VẼ HÌNH 2 — PHÂN PHỐI price_log MỖI TẬP (violin / kde)
# ═══════════════════════════════════════════════════════════════════════════

fig2, axes2 = plt.subplots(2, 4, figsize=(18, 9), sharey="row")
fig2.suptitle("Phân phối price_log trong từng tập — LAPTOP (hàng trên) & PC (hàng dưới)",
              fontsize=13, fontweight="bold")

for row_idx, (splits, ds_name) in enumerate([(laptop_splits, "LAPTOP"), (pc_splits, "PC")]):
    for col_idx, key in enumerate(SPLIT_NAMES.keys()):
        ax = axes2[row_idx][col_idx]
        s  = splits[key]

        positions  = []
        data_parts = []
        colors     = []
        labels_box = []

        for i, subset in enumerate(["train", "val", "test"]):
            if subset in s:
                data_parts.append(s[subset][1].values)
                positions.append(i + 1)
                colors.append(PALETTE[subset])
                labels_box.append(subset.capitalize())

        vp = ax.violinplot(data_parts, positions=positions,
                           showmedians=True, showextrema=True)
        for body, col in zip(vp["bodies"], colors):
            body.set_facecolor(col)
            body.set_alpha(0.55)
        vp["cmedians"].set_color("#333333")
        vp["cmedians"].set_linewidth(2)

        ax.set_xticks(positions)
        ax.set_xticklabels(labels_box, fontsize=9)
        ax.set_title(f"{SPLIT_NAMES[key]}", fontsize=10, fontweight="bold")
        ax.set_ylabel("price_log" if col_idx == 0 else "", fontsize=9)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.yaxis.grid(True, alpha=0.3, linestyle="--")
        ax.set_axisbelow(True)

        if col_idx == 0:
            ax.text(-0.22, 0.5, ds_name, transform=ax.transAxes,
                    fontsize=11, fontweight="bold", va="center", rotation=90)

plt.tight_layout()
path2 = os.path.join(OUTPUT_DIR, "fig2_price_distribution.png")
plt.savefig(path2, dpi=150, bbox_inches="tight")
plt.show()
print(f"  ✓ Đã lưu: {path2}")


# ═══════════════════════════════════════════════════════════════════════════
# VẼ HÌNH 3 — PHÂN PHỐI STRATIFY CLASS (price_tier / pc_segment)
# ═══════════════════════════════════════════════════════════════════════════

fig3, axes3 = plt.subplots(2, 4, figsize=(18, 9))
fig3.suptitle("Phân phối nhãn phân khúc (stratify) theo chiến lược chia",
              fontsize=13, fontweight="bold")

tier_labels_l = {0: "Ngân sách", 1: "Phổ thông", 2: "Tầm trung", 3: "Cao cấp", 4: "Premium"}
seg_labels_p  = {0: "Cơ bản", 1: "Văn phòng", 2: "Phổ thông", 3: "Tầm trung", 4: "Gaming", 5: "Workstation"}

for row_idx, (splits, ds_name, df_src, strat_col, class_labels) in enumerate([
    (laptop_splits, "LAPTOP", laptop, STRAT_L, tier_labels_l),
    (pc_splits,     "PC",     pc,     STRAT_P, seg_labels_p),
]):
    for col_idx, key in enumerate(SPLIT_NAMES.keys()):
        ax = axes3[row_idx][col_idx]
        s  = splits[key]

        train_X, train_y = s["train"]
        # lấy strat từ index
        idx_tr = train_X.index
        strat_tr = df_src.loc[idx_tr, strat_col]

        bars_data  = {}
        for subset in ["train", "val", "test"]:
            if subset not in s:
                continue
            X_part, _ = s[subset]
            idx_part  = X_part.index
            counts    = df_src.loc[idx_part, strat_col].value_counts().sort_index()
            total_n   = len(X_part)
            bars_data[subset] = {c: counts.get(c, 0) / total_n * 100
                                 for c in class_labels.keys()}

        x     = np.arange(len(class_labels))
        n_sub = len(bars_data)
        w     = 0.25
        offset = -(n_sub - 1) / 2 * w

        for i, (sub, sub_data) in enumerate(bars_data.items()):
            vals = [sub_data.get(c, 0) for c in class_labels.keys()]
            ax.bar(x + offset + i * w, vals, w,
                   label=sub.capitalize(), color=PALETTE[sub], alpha=0.85)

        ax.set_xticks(x)
        ax.set_xticklabels(list(class_labels.values()),
                           rotation=30, ha="right", fontsize=7.5)
        ax.set_title(f"{SPLIT_NAMES[key]}", fontsize=10, fontweight="bold")
        ax.set_ylabel("% mẫu" if col_idx == 0 else "", fontsize=9)
        ax.legend(fontsize=8, loc="upper right")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.yaxis.grid(True, alpha=0.3, linestyle="--")
        ax.set_axisbelow(True)

        if col_idx == 0:
            ax.text(-0.28, 0.5, ds_name, transform=ax.transAxes,
                    fontsize=11, fontweight="bold", va="center", rotation=90)

plt.tight_layout()
path3 = os.path.join(OUTPUT_DIR, "fig3_stratify_distribution.png")
plt.savefig(path3, dpi=150, bbox_inches="tight")
plt.show()
print(f"  ✓ Đã lưu: {path3}")

print("\n" + "=" * 60)
print("  HOÀN TẤT PHÂN CHIA — 3 hình đã lưu vào OUTPUT_DIR")
print("=" * 60)