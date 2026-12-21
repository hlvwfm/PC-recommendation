"""
==============================================================
01_train_xgboost.py
Huấn luyện XGBoost Regressor — LAPTOP & PC
  Input : file đã chia sẵn tại SPLITS_DIR
          laptop_split{ratio}_train/val/test.csv
          pc_split{ratio}_train/val/test.csv
  Output: models (.pkl) + 6 hình PNG → OUTPUT_DIR/XGBoost/

  Kết quả: 4 split × 2 dataset = 8 models + báo cáo so sánh
==============================================================
"""

import os, warnings, pickle
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import KFold, cross_validate
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

warnings.filterwarnings("ignore")

# ══════════════════════════════════════════════════════════════
#  CẤU HÌNH — chỉnh tại đây
# ══════════════════════════════════════════════════════════════
SPLITS_DIR   = r"D:\DACSM\04_model\splits"
OUTPUT_DIR   = r"D:\DACSM\04_model\trained\XGBoost"
RANDOM_STATE = 42

# Tên prefix file — đặt đúng tên file CSV của bạn
DATASET_CONFIGS = {
    "LAPTOP": "laptop",   # → laptop_split80_20_train.csv, ...
    "PC"    : "pc",       # → pc_split80_20_train.csv, ...
}

# 4 chiến lược chia — khớp với tên file
SPLIT_CONFIGS = {
    "80/20"    : {"prefix": "80_20",    "has_val": False},
    "80/10/10" : {"prefix": "80_10_10", "has_val": True },
    "70/15/15" : {"prefix": "70_15_15", "has_val": True },
    "70/30"    : {"prefix": "70_30",    "has_val": False},
}

# Features — đúng với tên cột trong file CSV đã chia
FEAT_LAPTOP = [
    "ram_gb", "ssd_gb", "screen_size", "refresh_hz", "weight_kg",
    "battery_whr", "cpu_gen", "wifi_gen", "brand_enc", "cpu_brand_enc",
    "cpu_series_enc", "vga_type_enc", "vga_brand_enc", "vga_tier_enc",
    "loai_ram_clean_enc", "screen_res_enc", "panel_type_enc",
]
FEAT_PC = [
    "ram_gb_pc", "storage_gb_pc", "cpu_gen_pc", "vram_gb_pc", "brand_enc",
    "cpu_brand_pc_enc", "cpu_series_pc_enc", "gpu_brand_pc_enc", "gpu_tier_pc_enc",
]
TARGET = "price_log"

MODEL_PARAMS = dict(
    n_estimators=400, max_depth=6, learning_rate=0.05,
    subsample=0.85, colsample_bytree=0.85,
    random_state=RANDOM_STATE, verbosity=0, n_jobs=-1,
)
COLORS = {
    "80/20": "#378ADD", "80/10/10": "#1D9E75",
    "70/15/15": "#D85A30", "70/30": "#7F77DD",
}

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════
#  LOADER — đọc file đã chia sẵn
# ══════════════════════════════════════════════════════════════
def load_split(ds_prefix: str, split_cfg: dict, feat_cols: list):
    """
    Đọc train / (val) / test từ file CSV đã chia.
    Trả về: X_tr, y_tr, X_val, y_val, X_te, y_te
            (X_val, y_val = None nếu split 2 chiều)
    """
    pfx = split_cfg["prefix"]
    base = os.path.join(SPLITS_DIR, f"{ds_prefix}_split{pfx}")

    tr  = pd.read_csv(f"{base}_train.csv").fillna(0)
    te  = pd.read_csv(f"{base}_test.csv").fillna(0)

    # Lọc chỉ lấy features có trong file
    feat_use = [f for f in feat_cols if f in tr.columns]

    X_tr, y_tr = tr[feat_use], tr[TARGET]
    X_te, y_te = te[feat_use], te[TARGET]

    if split_cfg["has_val"]:
        val = pd.read_csv(f"{base}_val.csv").fillna(0)
        X_val, y_val = val[feat_use], val[TARGET]
        return X_tr, y_tr, X_val, y_val, X_te, y_te, feat_use

    return X_tr, y_tr, None, None, X_te, y_te, feat_use


# ══════════════════════════════════════════════════════════════
#  METRICS
# ══════════════════════════════════════════════════════════════
def compute_metrics(y_true_log, y_pred_log):
    y_true = np.expm1(y_true_log)
    y_pred = np.expm1(y_pred_log)
    mae  = mean_absolute_error(y_true, y_pred) / 1e6
    rmse = np.sqrt(mean_squared_error(y_true, y_pred)) / 1e6
    mape = np.mean(np.abs((y_true - y_pred) / np.maximum(y_true, 1e-6))) * 100
    r2   = r2_score(y_true_log, y_pred_log)
    return {"MAE_M": mae, "RMSE_M": rmse, "MAPE": mape, "R2": r2}


# ══════════════════════════════════════════════════════════════
#  TRAIN — 1 dataset
# ══════════════════════════════════════════════════════════════
def run_dataset(ds_name: str, feat_cols: list):
    ds_prefix = DATASET_CONFIGS[ds_name]
    kf = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)

    results, feat_imp, resid_all = {}, {}, {}

    for split_name, split_cfg in SPLIT_CONFIGS.items():
        loaded = load_split(ds_prefix, split_cfg, feat_cols)
        X_tr, y_tr, X_val, y_val, X_te, y_te, feat_use = loaded

        # Train
        model = XGBRegressor(**MODEL_PARAMS)
        eval_set = [(X_te, y_te)] if X_val is None else [(X_val, y_val)]
        model.fit(X_tr, y_tr, eval_set=eval_set, verbose=False)

        # CV trên tập train
        cv = cross_validate(
            XGBRegressor(**MODEL_PARAMS), X_tr, y_tr,
            cv=kf, scoring="r2", return_train_score=True,
        )

        res = {
            "train"        : compute_metrics(y_tr.values, model.predict(X_tr)),
            "test"         : compute_metrics(y_te.values, model.predict(X_te)),
            "cv_train"     : cv["train_score"].mean(),
            "cv_train_std" : cv["train_score"].std(),
            "cv_val"       : cv["test_score"].mean(),
            "cv_val_std"   : cv["test_score"].std(),
            "n_train"      : len(X_tr),
            "n_test"       : len(X_te),
        }
        if X_val is not None:
            res["val"]   = compute_metrics(y_val.values, model.predict(X_val))
            res["n_val"] = len(X_val)

        results[split_name]   = res
        feat_imp[split_name]  = pd.Series(
            model.feature_importances_, index=feat_use
        ).sort_values(ascending=False)
        resid_all[split_name] = (y_te.values, model.predict(X_te))

        # Lưu model
        fname = f"xgb_{ds_name.lower()}_{split_name.replace('/','_')}.pkl"
        pickle.dump(model, open(os.path.join(OUTPUT_DIR, fname), "wb"))

        n_val_str = f" val={res['n_val']:>3}" if "n_val" in res else ""
        print(f"  [{ds_name}] {split_name:<12} "
              f"train={res['n_train']:>4} test={res['n_test']:>3}{n_val_str} | "
              f"MAE={res['test']['MAE_M']:.2f}M  "
              f"MAPE={res['test']['MAPE']:.1f}%  "
              f"R²={res['test']['R2']:.4f}  "
              f"CV={res['cv_val']:.3f}±{res['cv_val_std']:.3f}")

    return results, feat_imp, resid_all


# ══════════════════════════════════════════════════════════════
#  HÌNH 1 — Metrics comparison (Train vs Test, 4 splits)
# ══════════════════════════════════════════════════════════════
def plot_metrics_comparison(res_l, res_p, save_path):
    metric_keys = ["MAE_M", "MAPE", "R2"]
    metric_lbls = ["MAE (triệu VNĐ)", "MAPE (%)", "R²"]
    splits      = list(SPLIT_CONFIGS.keys())

    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    fig.suptitle("XGBoost — So sánh Metrics theo chiến lược chia dữ liệu",
                 fontsize=14, fontweight="bold")

    for row, (res, ds) in enumerate([(res_l, "LAPTOP"), (res_p, "PC")]):
        for col, (mk, ml) in enumerate(zip(metric_keys, metric_lbls)):
            ax = axes[row][col]
            vals_tr = [res[s]["train"][mk] for s in splits]
            vals_te = [res[s]["test"][mk]  for s in splits]
            x, w = np.arange(len(splits)), 0.35
            b1 = ax.bar(x - w/2, vals_tr, w, label="Train", color="#378ADD", alpha=0.85)
            b2 = ax.bar(x + w/2, vals_te, w, label="Test",  color="#D85A30", alpha=0.85)
            for bar in list(b1) + list(b2):
                h = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2, h + h*0.01,
                        f"{h:.2f}", ha="center", va="bottom", fontsize=8)
            ax.set_title(f"{ds} — {ml}", fontsize=10, fontweight="bold")
            ax.set_xticks(x); ax.set_xticklabels(splits, fontsize=9)
            ax.set_ylabel(ml, fontsize=9); ax.legend(fontsize=9)
            ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
            ax.yaxis.grid(True, alpha=0.3, linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 2 — CV Overfit: Train R² vs Val R²
# ══════════════════════════════════════════════════════════════
def plot_cv_overfitting(res_l, res_p, save_path):
    splits = list(SPLIT_CONFIGS.keys())
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("XGBoost — CV Train R² vs Val R² (Phát hiện Overfitting)",
                 fontsize=13, fontweight="bold")

    for ax, (res, ds) in zip(axes, [(res_l, "LAPTOP"), (res_p, "PC")]):
        cv_tr  = [res[s]["cv_train"]     for s in splits]
        cv_va  = [res[s]["cv_val"]       for s in splits]
        cv_std = [res[s]["cv_val_std"]   for s in splits]
        x = np.arange(len(splits))

        ax.plot(x, cv_tr, "o-", color="#378ADD", lw=2, ms=8, label="CV Train R²")
        ax.fill_between(x,
            [v - e for v, e in zip(cv_va, cv_std)],
            [v + e for v, e in zip(cv_va, cv_std)],
            alpha=0.18, color="#D85A30")
        ax.plot(x, cv_va, "s--", color="#D85A30", lw=2, ms=8, label="CV Val R² ± std")

        for i, (t, v) in enumerate(zip(cv_tr, cv_va)):
            gap = t - v
            clr = "#D85A30" if gap > 0.12 else "#1D9E75"
            ax.annotate(f"Δ={gap:.3f}", (i, min(t, v) - 0.025),
                        ha="center", fontsize=8.5, color=clr, fontweight="bold")

        ax.set_title(ds, fontsize=12, fontweight="bold")
        ax.set_xticks(x); ax.set_xticklabels(splits, fontsize=10)
        ax.set_ylabel("R²", fontsize=10); ax.set_ylim(0.5, 1.05)
        ax.axhline(0.90, color="gray", ls=":", lw=1, alpha=0.5, label="Target R²=0.90")
        ax.legend(fontsize=9)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        ax.yaxis.grid(True, alpha=0.3, linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 3 — Residual Plot (2×4 grid)
# ══════════════════════════════════════════════════════════════
def plot_residuals(resid_l, resid_p, save_path):
    splits = list(SPLIT_CONFIGS.keys())
    fig, axes = plt.subplots(2, 4, figsize=(18, 9))
    fig.suptitle("XGBoost — Residual Plot (Actual − Predicted trên tập Test)",
                 fontsize=13, fontweight="bold")

    for row, (resid, ds) in enumerate([(resid_l, "LAPTOP"), (resid_p, "PC")]):
        for col, sp in enumerate(splits):
            ax = axes[row][col]
            y_t, y_p = resid[sp]
            actual  = np.expm1(y_t) / 1e6
            pred    = np.expm1(y_p) / 1e6
            resid_v = actual - pred

            ax.scatter(pred, resid_v, alpha=0.45, s=18,
                       color=list(COLORS.values())[col], edgecolors="none")
            ax.axhline(0, color="black", lw=1.5, ls="--")
            ax.axhline( np.std(resid_v), color="gray", lw=0.8, ls=":")
            ax.axhline(-np.std(resid_v), color="gray", lw=0.8, ls=":")
            ax.set_title(f"{ds} {sp}", fontsize=9.5, fontweight="bold")
            ax.set_xlabel("Predicted (triệu VNĐ)", fontsize=8.5)
            ax.set_ylabel("Residual (triệu VNĐ)" if col == 0 else "", fontsize=8.5)
            ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
            ax.text(0.97, 0.97, f"std={np.std(resid_v):.1f}M",
                    transform=ax.transAxes, ha="right", va="top",
                    fontsize=8, color="dimgray")

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 4 — Feature Importance (split 80/20)
# ══════════════════════════════════════════════════════════════
def plot_feature_importance(fi_l, fi_p, save_path):
    fig, axes = plt.subplots(1, 2, figsize=(14, 7))
    fig.suptitle("XGBoost — Feature Importance (split 80/20)",
                 fontsize=13, fontweight="bold")

    for ax, (fi, ds) in zip(axes, [(fi_l["80/20"], "LAPTOP"), (fi_p["80/20"], "PC")]):
        top  = fi.head(15)
        clrs = ["#378ADD" if i == 0 else "#B5D4F4" for i in range(len(top))]
        bars = ax.barh(top.index[::-1], top.values[::-1],
                       color=clrs[::-1], edgecolor="none", height=0.7)
        for bar, val in zip(bars, top.values[::-1]):
            ax.text(bar.get_width() + 0.001, bar.get_y() + bar.get_height()/2,
                    f"{val:.3f}", va="center", fontsize=8.5)
        ax.set_title(ds, fontsize=11, fontweight="bold")
        ax.set_xlabel("Importance Score", fontsize=10)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        ax.xaxis.grid(True, alpha=0.3, linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 5 — Actual vs Predicted scatter (80/20)
# ══════════════════════════════════════════════════════════════
def plot_actual_vs_pred(resid_l, resid_p, save_path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("XGBoost — Actual vs Predicted (tập Test · split 80/20)",
                 fontsize=13, fontweight="bold")

    for ax, (resid, ds) in zip(axes, [(resid_l, "LAPTOP"), (resid_p, "PC")]):
        y_t, y_p = resid["80/20"]
        actual   = np.expm1(y_t) / 1e6
        pred     = np.expm1(y_p) / 1e6
        lim_max  = max(actual.max(), pred.max()) * 1.05

        ax.scatter(actual, pred, alpha=0.45, s=18, color="#378ADD", edgecolors="none")
        ax.plot([0, lim_max], [0, lim_max], "r--", lw=1.5, label="Perfect fit")
        ax.set_xlim(0, lim_max); ax.set_ylim(0, lim_max)
        ax.set_xlabel("Actual (triệu VNĐ)", fontsize=10)
        ax.set_ylabel("Predicted (triệu VNĐ)", fontsize=10)
        ax.set_title(ds, fontsize=11, fontweight="bold"); ax.legend(fontsize=9)
        ax.text(0.05, 0.93, f"R² = {r2_score(y_t, y_p):.4f}",
                transform=ax.transAxes, fontsize=10,
                fontweight="bold", color="#D85A30")
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 6 — Bảng tổng hợp metrics tất cả split × dataset
# ══════════════════════════════════════════════════════════════
def plot_summary_table(res_l, res_p, save_path):
    splits = list(SPLIT_CONFIGS.keys())
    rows   = []
    for ds, res in [("LAPTOP", res_l), ("PC", res_p)]:
        for sp in splits:
            r = res[sp]
            rows.append({
                "Dataset": ds, "Split": sp,
                "N Train": r["n_train"], "N Test": r["n_test"],
                "MAE(M)": f"{r['test']['MAE_M']:.2f}",
                "RMSE(M)": f"{r['test']['RMSE_M']:.2f}",
                "MAPE(%)": f"{r['test']['MAPE']:.1f}",
                "R²": f"{r['test']['R2']:.4f}",
                "CV Val R²": f"{r['cv_val']:.3f}±{r['cv_val_std']:.3f}",
                "Overfit Δ": f"{r['cv_train'] - r['cv_val']:.3f}",
            })

    df_sum = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(16, 5))
    ax.axis("off")
    tbl = ax.table(
        cellText=df_sum.values,
        colLabels=df_sum.columns,
        cellLoc="center", loc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9.5)
    tbl.scale(1, 1.6)

    # Color header
    for j in range(len(df_sum.columns)):
        tbl[0, j].set_facecolor("#378ADD")
        tbl[0, j].set_text_props(color="white", fontweight="bold")

    # Color alternating rows
    for i in range(1, len(df_sum) + 1):
        color = "#EBF3FF" if i % 2 == 0 else "white"
        for j in range(len(df_sum.columns)):
            tbl[i, j].set_facecolor(color)

    ax.set_title("XGBoost — Bảng tổng hợp kết quả (4 split × LAPTOP + PC)",
                 fontsize=13, fontweight="bold", pad=20)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 65)
    print("  XGBoost — Load từ file CSV đã chia · LAPTOP & PC")
    print(f"  Splits dir : {SPLITS_DIR}")
    print(f"  Output dir : {OUTPUT_DIR}")
    print("=" * 65)

    print("\n📊 LAPTOP:")
    res_l, fi_l, resid_l = run_dataset("LAPTOP", FEAT_LAPTOP)

    print("\n📊 PC:")
    res_p, fi_p, resid_p = run_dataset("PC", FEAT_PC)

    out = OUTPUT_DIR
    plot_metrics_comparison(res_l, res_p,
        os.path.join(out, "xgb_fig1_metrics_comparison.png"))
    plot_cv_overfitting(res_l, res_p,
        os.path.join(out, "xgb_fig2_cv_overfit.png"))
    plot_residuals(resid_l, resid_p,
        os.path.join(out, "xgb_fig3_residuals.png"))
    plot_feature_importance(fi_l, fi_p,
        os.path.join(out, "xgb_fig4_feature_importance.png"))
    plot_actual_vs_pred(resid_l, resid_p,
        os.path.join(out, "xgb_fig5_actual_vs_pred.png"))
    plot_summary_table(res_l, res_p,
        os.path.join(out, "xgb_fig6_summary_table.png"))

    print("\n" + "=" * 65)
    print("  XGBoost HOÀN TẤT — Models + 6 hình → OUTPUT_DIR")
    print("=" * 65)
