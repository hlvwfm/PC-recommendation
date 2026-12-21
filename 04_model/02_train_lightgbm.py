"""
==============================================================
02_train_lightgbm.py
Huấn luyện LightGBM Regressor — LAPTOP & PC
  Input : file đã chia sẵn tại SPLITS_DIR
          laptop_split{ratio}_train/val/test.csv
          pc_split{ratio}_train/val/test.csv
  Output: models (.pkl) + 6 hình PNG → OUTPUT_DIR/LightGBM/

  Kết quả: 4 split × 2 dataset = 8 models + báo cáo so sánh
==============================================================
"""

import os, warnings, pickle
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import KFold, cross_validate
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from lightgbm import LGBMRegressor, early_stopping, log_evaluation

warnings.filterwarnings("ignore")

# ══════════════════════════════════════════════════════════════
#  CẤU HÌNH
# ══════════════════════════════════════════════════════════════
SPLITS_DIR   = r"D:\DACSM\04_model\splits"
OUTPUT_DIR   = r"D:\DACSM\04_model\trained\LightGBM"
RANDOM_STATE = 42

DATASET_CONFIGS = {
    "LAPTOP": "laptop",
    "PC"    : "pc",
}

SPLIT_CONFIGS = {
    "80/20"    : {"prefix": "80_20",    "has_val": False},
    "80/10/10" : {"prefix": "80_10_10", "has_val": True },
    "70/15/15" : {"prefix": "70_15_15", "has_val": True },
    "70/30"    : {"prefix": "70_30",    "has_val": False},
}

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
    n_estimators=500, max_depth=6, learning_rate=0.04,
    num_leaves=63, subsample=0.85, colsample_bytree=0.85,
    min_child_samples=20, reg_alpha=0.1, reg_lambda=0.1,
    random_state=RANDOM_STATE, verbose=-1, n_jobs=-1,
)
COLORS = {
    "80/20": "#1D9E75", "80/10/10": "#378ADD",
    "70/15/15": "#EF9F27", "70/30": "#7F77DD",
}

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════
#  LOADER
# ══════════════════════════════════════════════════════════════
def load_split(ds_prefix: str, split_cfg: dict, feat_cols: list):
    pfx  = split_cfg["prefix"]
    base = os.path.join(SPLITS_DIR, f"{ds_prefix}_split{pfx}")

    tr = pd.read_csv(f"{base}_train.csv").fillna(0)
    te = pd.read_csv(f"{base}_test.csv").fillna(0)
    feat_use = [f for f in feat_cols if f in tr.columns]

    X_tr, y_tr = tr[feat_use], tr[TARGET]
    X_te, y_te = te[feat_use], te[TARGET]

    if split_cfg["has_val"]:
        val = pd.read_csv(f"{base}_val.csv").fillna(0)
        X_val, y_val = val[feat_use], val[TARGET]
        return X_tr, y_tr, X_val, y_val, X_te, y_te, feat_use

    return X_tr, y_tr, None, None, X_te, y_te, feat_use


def compute_metrics(y_true_log, y_pred_log):
    y_true = np.expm1(y_true_log)
    y_pred = np.expm1(y_pred_log)
    mae  = mean_absolute_error(y_true, y_pred) / 1e6
    rmse = np.sqrt(mean_squared_error(y_true, y_pred)) / 1e6
    mape = np.mean(np.abs((y_true - y_pred) / np.maximum(y_true, 1e-6))) * 100
    r2   = r2_score(y_true_log, y_pred_log)
    return {"MAE_M": mae, "RMSE_M": rmse, "MAPE": mape, "R2": r2}


# ══════════════════════════════════════════════════════════════
#  TRAIN
# ══════════════════════════════════════════════════════════════
def run_dataset(ds_name: str, feat_cols: list):
    ds_prefix = DATASET_CONFIGS[ds_name]
    kf = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    results, feat_imp, resid_all = {}, {}, {}

    for split_name, split_cfg in SPLIT_CONFIGS.items():
        X_tr, y_tr, X_val, y_val, X_te, y_te, feat_use = \
            load_split(ds_prefix, split_cfg, feat_cols)

        model = LGBMRegressor(**MODEL_PARAMS)
        cb    = [early_stopping(50, verbose=False), log_evaluation(-1)]

        if X_val is not None:
            model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], callbacks=cb)
        else:
            model.fit(X_tr, y_tr)

        cv = cross_validate(
            LGBMRegressor(**MODEL_PARAMS), X_tr, y_tr,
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

        fname = f"lgbm_{ds_name.lower()}_{split_name.replace('/','_')}.pkl"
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
#  HÌNH 1 — Metrics comparison
# ══════════════════════════════════════════════════════════════
def plot_metrics_comparison(res_l, res_p, save_path):
    metrics = [("MAE_M", "MAE (triệu VNĐ)"), ("MAPE", "MAPE (%)"), ("R2", "R²")]
    splits  = list(SPLIT_CONFIGS.keys())
    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    fig.suptitle("LightGBM — So sánh Metrics theo chiến lược chia dữ liệu",
                 fontsize=14, fontweight="bold")

    for row, (res, ds) in enumerate([(res_l, "LAPTOP"), (res_p, "PC")]):
        for col, (mk, ml) in enumerate(metrics):
            ax = axes[row][col]
            vals_tr = [res[s]["train"][mk] for s in splits]
            vals_te = [res[s]["test"][mk]  for s in splits]
            x, w = np.arange(len(splits)), 0.35
            b1 = ax.bar(x - w/2, vals_tr, w, label="Train", color="#1D9E75", alpha=0.85)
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
#  HÌNH 2 — CV Overfit
# ══════════════════════════════════════════════════════════════
def plot_cv_overfit(res_l, res_p, save_path):
    splits = list(SPLIT_CONFIGS.keys())
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("LightGBM — CV Train R² vs Val R²", fontsize=13, fontweight="bold")

    for ax, (res, ds) in zip(axes, [(res_l, "LAPTOP"), (res_p, "PC")]):
        cv_tr  = [res[s]["cv_train"]   for s in splits]
        cv_va  = [res[s]["cv_val"]     for s in splits]
        cv_std = [res[s]["cv_val_std"] for s in splits]
        x = np.arange(len(splits))

        ax.plot(x, cv_tr, "o-", color="#1D9E75", lw=2, ms=8, label="CV Train R²")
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
        ax.axhline(0.90, color="gray", ls=":", lw=1, alpha=0.5)
        ax.legend(fontsize=9)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        ax.yaxis.grid(True, alpha=0.3, linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 3 — Residuals
# ══════════════════════════════════════════════════════════════
def plot_residuals(resid_l, resid_p, save_path):
    splits = list(SPLIT_CONFIGS.keys())
    fig, axes = plt.subplots(2, 4, figsize=(18, 9))
    fig.suptitle("LightGBM — Residual Plot (tập Test)", fontsize=13, fontweight="bold")

    for row, (resid, ds) in enumerate([(resid_l, "LAPTOP"), (resid_p, "PC")]):
        for col, sp in enumerate(splits):
            ax = axes[row][col]
            y_t, y_p = resid[sp]
            actual  = np.expm1(y_t) / 1e6
            pred    = np.expm1(y_p) / 1e6
            rv      = actual - pred

            ax.scatter(pred, rv, alpha=0.45, s=18,
                       color=list(COLORS.values())[col], edgecolors="none")
            ax.axhline(0, color="black", lw=1.5, ls="--")
            ax.axhline( np.std(rv), color="gray", lw=0.8, ls=":")
            ax.axhline(-np.std(rv), color="gray", lw=0.8, ls=":")
            ax.set_title(f"{ds} {sp}", fontsize=9.5, fontweight="bold")
            ax.set_xlabel("Predicted (M₫)", fontsize=8.5)
            ax.set_ylabel("Residual (M₫)" if col == 0 else "", fontsize=8.5)
            ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
            ax.text(0.97, 0.97, f"std={np.std(rv):.1f}M",
                    transform=ax.transAxes, ha="right", va="top",
                    fontsize=8, color="dimgray")

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 4 — Feature Importance
# ══════════════════════════════════════════════════════════════
def plot_feature_importance(fi_l, fi_p, save_path):
    fig, axes = plt.subplots(1, 2, figsize=(14, 7))
    fig.suptitle("LightGBM — Feature Importance (split 80/20)",
                 fontsize=13, fontweight="bold")

    for ax, (fi, ds) in zip(axes, [(fi_l["80/20"], "LAPTOP"), (fi_p["80/20"], "PC")]):
        top  = fi.head(15)
        clrs = ["#1D9E75" if i == 0 else "#9FE1CB" for i in range(len(top))]
        bars = ax.barh(top.index[::-1], top.values[::-1],
                       color=clrs[::-1], edgecolor="none", height=0.7)
        for bar, val in zip(bars, top.values[::-1]):
            ax.text(bar.get_width() + max(top.values)*0.005,
                    bar.get_y() + bar.get_height()/2,
                    f"{val:.0f}", va="center", fontsize=8.5)
        ax.set_title(ds, fontsize=11, fontweight="bold")
        ax.set_xlabel("Importance Score (split_gain)", fontsize=10)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        ax.xaxis.grid(True, alpha=0.3, linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 5 — Actual vs Predicted
# ══════════════════════════════════════════════════════════════
def plot_actual_vs_pred(resid_l, resid_p, save_path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("LightGBM — Actual vs Predicted (split 80/20)",
                 fontsize=13, fontweight="bold")

    for ax, (resid, ds) in zip(axes, [(resid_l, "LAPTOP"), (resid_p, "PC")]):
        y_t, y_p = resid["80/20"]
        actual   = np.expm1(y_t) / 1e6
        pred     = np.expm1(y_p) / 1e6
        lmax     = max(actual.max(), pred.max()) * 1.05

        ax.scatter(actual, pred, alpha=0.45, s=18, color="#1D9E75", edgecolors="none")
        ax.plot([0, lmax], [0, lmax], "r--", lw=1.5, label="Perfect fit")
        ax.set_xlim(0, lmax); ax.set_ylim(0, lmax)
        ax.set_xlabel("Actual (M₫)", fontsize=10)
        ax.set_ylabel("Predicted (M₫)", fontsize=10)
        ax.set_title(ds, fontsize=11, fontweight="bold"); ax.legend(fontsize=9)
        ax.text(0.05, 0.93, f"R² = {r2_score(y_t, y_p):.4f}",
                transform=ax.transAxes, fontsize=10,
                fontweight="bold", color="#D85A30")
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  HÌNH 6 — MAPE theo phân khúc giá
# ══════════════════════════════════════════════════════════════
def plot_mape_by_tier(resid_l, resid_p, save_path):
    """Phân tích MAPE theo dải giá (chia đều theo quantile)"""
    splits = list(SPLIT_CONFIGS.keys())
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("LightGBM — MAPE theo phân khúc giá (split 80/20)",
                 fontsize=13, fontweight="bold")

    for ax, (resid, ds) in zip(axes, [(resid_l, "LAPTOP"), (resid_p, "PC")]):
        y_t, y_p = resid["80/20"]
        actual   = np.expm1(y_t) / 1e6
        pred     = np.expm1(y_p) / 1e6

        # Chia 5 phân khúc theo quantile
        labels = ["Ngân sách", "Phổ thông", "Tầm trung", "Cao cấp", "Premium"]
        bins   = pd.qcut(actual, q=5, labels=labels, duplicates="drop")
        mapes  = {}
        for lbl in labels:
            mask = bins == lbl
            if mask.sum() == 0:
                continue
            mapes[lbl] = np.mean(
                np.abs((actual[mask] - pred[mask]) / np.maximum(actual[mask], 1))
            ) * 100

        names = list(mapes.keys())
        vals  = list(mapes.values())
        clrs  = ["#D85A30" if v > 20 else "#1D9E75" for v in vals]
        bars  = ax.bar(names, vals, color=clrs, alpha=0.85, edgecolor="none")
        for bar, v in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                    f"{v:.1f}%", ha="center", fontsize=9, fontweight="bold")

        ax.axhline(10, color="gray",     ls="--", lw=1,   label="10% target")
        ax.axhline(20, color="#EF9F27",  ls=":",  lw=1.2, label="20% warning")
        ax.set_title(ds, fontsize=11, fontweight="bold")
        ax.set_ylabel("MAPE (%)", fontsize=10)
        ax.tick_params(axis="x", rotation=15)
        ax.legend(fontsize=9)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        ax.yaxis.grid(True, alpha=0.3, linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight"); plt.show()
    print(f"  ✓ {save_path}")


# ══════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 65)
    print("  LightGBM — Load từ file CSV đã chia · LAPTOP & PC")
    print(f"  Splits dir : {SPLITS_DIR}")
    print(f"  Output dir : {OUTPUT_DIR}")
    print("=" * 65)

    print("\n📊 LAPTOP:")
    res_l, fi_l, resid_l = run_dataset("LAPTOP", FEAT_LAPTOP)

    print("\n📊 PC:")
    res_p, fi_p, resid_p = run_dataset("PC", FEAT_PC)

    out = OUTPUT_DIR
    plot_metrics_comparison(res_l, res_p,
        os.path.join(out, "lgbm_fig1_metrics_comparison.png"))
    plot_cv_overfit(res_l, res_p,
        os.path.join(out, "lgbm_fig2_cv_overfit.png"))
    plot_residuals(resid_l, resid_p,
        os.path.join(out, "lgbm_fig3_residuals.png"))
    plot_feature_importance(fi_l, fi_p,
        os.path.join(out, "lgbm_fig4_feature_importance.png"))
    plot_actual_vs_pred(resid_l, resid_p,
        os.path.join(out, "lgbm_fig5_actual_vs_pred.png"))
    plot_mape_by_tier(resid_l, resid_p,
        os.path.join(out, "lgbm_fig6_mape_by_tier.png"))

    print("\n" + "=" * 65)
    print("  LightGBM HOÀN TẤT — Models + 6 hình → OUTPUT_DIR")
    print("=" * 65)
