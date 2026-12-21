#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
#  PIPELINE TIỀN XỬ LÝ & CHUẨN HÓA DỮ LIỆU LAPTOP
#  Đề tài: Hệ thống tư vấn cấu hình PC & Laptop
#
#  Bám sát tài liệu: Pipeline_Tien_Xu_Ly_Va_Chuan_Hoa_Du_Lieu_V2.docx
#
#  Cấu trúc 3 tầng đầu ra:
#    ├── laptop_kmeans_ready.csv     → K-Means (chỉ số, đã StandardScaler)
#    ├── laptop_catboost_ready.csv   → CatBoost / LightGBM (Mixed Data)
#    └── laptop_recordlinkage_ready.csv → Record Linkage (chuỗi đã làm sạch)
#
#  USAGE:
#    python laptop_pipeline.py                          ← batch đầy đủ
#    python laptop_pipeline.py --input path/to/file.csv ← file tuỳ chỉnh
#    python laptop_pipeline.py --report                 ← in báo cáo fill rate
# =============================================================================

from __future__ import annotations
import os, re, argparse, unicodedata, warnings
import numpy  as np
import pandas as pd
from pathlib  import Path
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────────────────
INPUT_PATH  = r"D:\DACSM\03_data_train\data\ALL_LAPTOP.csv"
OUTPUT_DIR  = r"D:\DACSM\03_data_train\data_tienxuli"

# ── Schema cột đầu ra ─────────────────────────────────────────────────────────
CORE_COLS = [                     # Tầng 1 — Base Features
    "product_name", "brand", "shop_name",
    "price_num",                  # VND (số nguyên)
    "cpu_model",                  # chuỗi sạch VD: "Core i7-13700H"
    "cpu_brand",                  # "Intel" / "AMD"
    "vga_model",                  # chuỗi sạch VD: "RTX 4060 Laptop"
    "vga_type",                   # "NVIDIA" / "AMD" / "Intel"
    "ram_gb",                     # số thực VD: 16.0
    "ram_type",                   # "DDR5" / "LPDDR5X" / …
    "ssd_gb",                     # số thực VD: 512.0 (1TB→1024)
    "screen_inch",                # số thực VD: 14.0
    "screen_panel",               # "IPS" / "OLED" / "TN" / …
    "screen_resolution",          # "FHD" / "QHD" / "4K" / …
    "refresh_hz",                 # số thực VD: 144.0
    "weight_kg",                  # số thực VD: 1.72
    "nhu_cau",                    # nhãn nhu cầu gốc
    "nhu_cau_clean",              # nhãn chuẩn hóa cho ML
]


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 1 — HELPERS & EXTRACTION PRIMITIVES
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

def _safe(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return str(val).strip()


def _first_token(text: str, sep: str = "|") -> str:
    """Lấy phần tử đầu tiên trong chuỗi multi-value (phân cách bằng sep)."""
    return _safe(text).split(sep)[0].strip()


def _remove_noise(text: str) -> str:
    """
    Xoá các từ tiếp thị lặp lại, ký tự đặc biệt — phục vụ Record Linkage.
    Theo tài liệu mục 2 (Record Linkage preprocessing).
    """
    text = text.lower()
    # Xoá từ khoá quảng cáo phổ biến
    noise_words = [
        r'\bnew\b', r'\bofficial\b', r'\bchính hãng\b', r'\bsale\b',
        r'\bgenuine\b', r'\bbảo hành\b', r'\bfreeship\b', r'\bkm\b',
        r'\bgiảm giá\b', r'\bkhuyến mãi\b', r'\btặng\b', r'\bmiễn phí\b',
        r'\bfree\b', r'\btrả góp\b', r'\blắp sẵn\b', r'\bkèm\b',
    ]
    for w in noise_words:
        text = re.sub(w, '', text, flags=re.IGNORECASE)
    # Xoá dấu câu, ngoặc, gạch ngang
    text = re.sub(r'[()[\]{}\-_/\\,;:!?"\']', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


# ── BRAND extraction từ product_name ──────────────────────────────────────────
_KNOWN_BRANDS = [
    "Asus", "Dell", "HP", "Lenovo", "Acer", "MSI", "LG", "Samsung",
    "Apple", "Gigabyte", "Huawei", "Microsoft", "Razer", "Toshiba",
    "Fujitsu", "Vaio", "Avita", "Masstel", "Chuwi", "Mechrevo",
]
_BRAND_RE = re.compile(
    r'\b(' + '|'.join(re.escape(b) for b in _KNOWN_BRANDS) + r')\b',
    re.IGNORECASE,
)

def extract_brand(product_name: str, brand_raw: str) -> str:
    if _safe(brand_raw):
        return _safe(brand_raw).title().strip()
    m = _BRAND_RE.search(_safe(product_name))
    return m.group(1).title() if m else "Unknown"


# ── PRICE extraction ──────────────────────────────────────────────────────────
def extract_price(val) -> float:
    """Đọc giá → float VND. Xử lý dấu phẩy, dấu chấm, chuỗi '38.990.000'."""
    s = _safe(val).replace('\xa0', '').replace(' ', '')
    s = re.sub(r'[^\d.,]', '', s)
    # "38.990.000" → loại dấu chấm ngàn
    if s.count('.') > 1:
        s = s.replace('.', '')
    s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return np.nan


# ── RAM extraction ────────────────────────────────────────────────────────────
_RAM_GB_RE   = re.compile(r'(\d+(?:\.\d+)?)\s*GB', re.I)
_RAM_TYPE_RE = re.compile(
    r'\b(LPDDR5X|LPDDR5|LPDDR4X|LPDDR4|DDR5|DDR4|DDR3|LPDDR3)\b', re.I
)

def extract_ram_gb(val) -> float:
    """'16GB DDR5 …' | '32 | 32 | 32GB' → 16.0 / 32.0"""
    s = _first_token(_safe(val), '|')
    # Nếu token đầu chỉ là số thuần (VD: "32 | 32 | 32GB …")
    m = re.match(r'^\s*(\d+)\s*$', s)
    if m:
        return float(m.group(1))
    m = _RAM_GB_RE.search(s)
    return float(m.group(1)) if m else np.nan

def extract_ram_type(val) -> str:
    """Trả về chuẩn RAM (DDR5, LPDDR5X, …) — ưu tiên chuẩn chi tiết hơn."""
    for part in _safe(val).split('|'):
        m = _RAM_TYPE_RE.search(part)
        if m:
            return m.group(1).upper()
    return "Unknown"


# ── SSD extraction ────────────────────────────────────────────────────────────
_SSD_TB_RE = re.compile(r'(\d+(?:\.\d+)?)\s*TB', re.I)
_SSD_GB_RE = re.compile(r'(\d+(?:\.\d+)?)\s*GB', re.I)

def extract_ssd_gb(val) -> float:
    """'512GB' → 512 | '1TB' → 1024 | '1TB | 1TB PCIe…' → 1024"""
    s = _first_token(_safe(val), '|')
    m = _SSD_TB_RE.search(s)
    if m:
        return float(m.group(1)) * 1024
    m = _SSD_GB_RE.search(s)
    return float(m.group(1)) if m else np.nan


# ── WEIGHT extraction ─────────────────────────────────────────────────────────
_WEIGHT_RE = re.compile(r'(\d+(?:[.,]\d+)?)\s*kg', re.I)

def extract_weight_kg(val) -> float:
    """'1.72 kg' | '1.28 kg | 1.28 kg' | '1.28kg kg' → 1.72 / 1.28"""
    s = _first_token(_safe(val), '|')
    m = _WEIGHT_RE.search(s)
    if m:
        return float(m.group(1).replace(',', '.'))
    return np.nan


# ── CPU extraction ────────────────────────────────────────────────────────────
_CPU_INTEL_RE = re.compile(
    r'(?:Intel\s+)?(?:Core™?\s+)?((?:Ultra\s+)?(?:i[3579]|U[357])\s*[-\s]?\w+\b)',
    re.I,
)
_CPU_AMD_RE = re.compile(
    r'(?:AMD\s+)?(?:Ryzen™?\s+)?((?:\d+\s+)?\d{4}\w*\b)', re.I
)
_CPU_BRAND_RE = re.compile(r'\b(Intel|AMD|Qualcomm|Apple)\b', re.I)

def extract_cpu_model(val) -> str:
    """
    'Intel Core i7-1360P | Intel Core…' → 'Core i7-1360P'
    'AMD Ryzen™ 9 8945HS | …'          → 'Ryzen 9 8945HS'
    """
    s = _first_token(_safe(val), '|')
    # Xoá ™ ® ©
    s = re.sub(r'[™®©]', '', s).strip()
    # Intel
    m_i = re.search(
        r'(Core\s+(?:Ultra\s+)?\w+\s*-?\w+|'
        r'Celeron\s+\w+|Pentium\s+\w+|Xeon\s+\w+)',
        s, re.I,
    )
    if m_i:
        return re.sub(r'\s+', ' ', m_i.group(1)).strip()
    # AMD
    m_a = re.search(
        r'(Ryzen\s+(?:AI\s+)?\d+\s+\w+|Athlon\s+\w+)', s, re.I
    )
    if m_a:
        return re.sub(r'\s+', ' ', m_a.group(1)).strip()
    # Fallback: first 40 chars of first pipe-token
    return s[:40].strip() or "Unknown"

def extract_cpu_brand(val) -> str:
    m = _CPU_BRAND_RE.search(_safe(val))
    return m.group(1).title() if m else "Unknown"


# ── VGA extraction ────────────────────────────────────────────────────────────
_VGA_NVIDIA_RE = re.compile(
    r'((?:GeForce\s+)?RTX\s*\d{4}(?:\s*Ti|\s*Super)?(?:\s+Laptop(?:\s+GPU)?)?|'
    r'(?:GeForce\s+)?GTX\s*\d{4}(?:\s*Ti|\s*Super)?(?:\s+Laptop(?:\s+GPU)?)?|'
    r'MX\s*\d{3,4})',
    re.I,
)
_VGA_AMD_RE = re.compile(
    r'(RX\s*\d{4}(?:\s*XT|\s*XTX)?(?:\s+Laptop(?:\s+GPU)?)?|'
    r'Radeon\s+\w+(?:\s+\w+)?)',
    re.I,
)
_VGA_INTEL_RE = re.compile(
    r'(Iris\s+Xe(?:\s+Graphics)?|Arc\s+\w+(?:\s+Graphics)?|'
    r'UHD\s+Graphics(?:\s+\w+)?|HD\s+Graphics(?:\s+\w+)?)',
    re.I,
)

def extract_vga_model(val) -> str:
    s = _first_token(re.sub(r'[™®©]', '', _safe(val)), '|')
    for pat in [_VGA_NVIDIA_RE, _VGA_AMD_RE, _VGA_INTEL_RE]:
        m = pat.search(s)
        if m:
            return re.sub(r'\s+', ' ', m.group(1)).strip()
    return s[:50].strip() or "Unknown"

def extract_vga_type(val) -> str:
    s = _safe(val).upper()
    if 'NVIDIA' in s or 'RTX' in s or 'GTX' in s or 'MX' in s:
        return 'NVIDIA'
    if 'AMD' in s or 'RADEON' in s or re.search(r'\bRX\s*\d', s):
        return 'AMD'
    return 'Intel'


# ── SCREEN extraction ─────────────────────────────────────────────────────────
_SCREEN_INCH_RE  = re.compile(r'(\d{1,2}(?:\.\d+)?)\s*(?:inch|")', re.I)
_SCREEN_PANEL_RE = re.compile(
    r'\b(OLED|AMOLED|IPS|VA|TN|QLED|Mini[\s-]?LED|Nano[\s-]?IPS)\b', re.I
)
_SCREEN_RES_RE   = re.compile(
    r'\b(4K|UHD|3K|QHD|WQXGA|WUXGA|QWXGA|FHD|HD\+|HD|WQHD|'
    r'2K|WQHD|2560\s*x\s*\d+|1920\s*x\s*\d+|3840\s*x\s*\d+|'
    r'2880\s*x\s*\d+|2560\s*x\s*\d+)\b',
    re.I,
)

def extract_screen_inch(val) -> float:
    for part in _safe(val).split('|'):
        m = _SCREEN_INCH_RE.search(part)
        if m:
            return float(m.group(1))
    return np.nan

def extract_screen_panel(val) -> str:
    for part in _safe(val).split('|'):
        m = _SCREEN_PANEL_RE.search(part)
        if m:
            raw = m.group(1).upper().replace(' ', '').replace('-', '')
            # Chuẩn hóa alias
            if raw in ('AMOLED',): return 'OLED'
            if 'NANOIPS' in raw: return 'IPS'
            if 'MINILED' in raw: return 'Mini-LED'
            return raw
    return "Unknown"

def extract_screen_res(val) -> str:
    """'WQXGA (2560 x 1600)' → 'QHD' | '1920 x 1080' → 'FHD'"""
    alias = {
        'FHD': ['FHD', '1920X1080', '1920 X 1080'],
        'QHD': ['QHD', 'WQHD', '2560X1440', '2560 X 1440', 'WQXGA', '2560X1600'],
        '4K' : ['4K', 'UHD', '3840X2160', '3840 X 2160'],
        '3K' : ['3K', '2880X1800', '2880 X 1800'],
        'HD' : ['HD+', 'HD'],
    }
    text = _safe(val).upper()
    for parts in text.split('|'):
        parts = parts.replace(' ', '')
        for label, keys in alias.items():
            for k in keys:
                if k.replace(' ', '') in parts.replace(' ', ''):
                    return label
        # Fallback regex
        m = _SCREEN_RES_RE.search(parts)
        if m:
            return m.group(1).upper()
    return "Unknown"


# ── REFRESH RATE extraction ───────────────────────────────────────────────────
_HZ_RE = re.compile(r'(\d{2,3})\s*[Hh]z')

def extract_refresh_hz(val_hz_col, val_screen_col) -> float:
    """Ưu tiên cột tan_so_quet, fallback vào chuỗi man_hinh."""
    for v in [val_hz_col, val_screen_col]:
        m = _HZ_RE.search(_safe(v))
        if m:
            return float(m.group(1))
    return np.nan


# ── NHU_CAU chuẩn hóa ─────────────────────────────────────────────────────────
_NHU_CAU_MAP = {
    'gaming'          : 'Gaming',
    'game'            : 'Gaming',
    'văn phòng'       : 'Van_Phong',
    'van phong'       : 'Van_Phong',
    'doanh nghiệp'    : 'Van_Phong',
    'doanh nghiep'    : 'Van_Phong',
    'học sinh'        : 'Hoc_Sinh',
    'sinh viên'       : 'Hoc_Sinh',
    'hoc sinh'        : 'Hoc_Sinh',
    'sinh vien'       : 'Hoc_Sinh',
    'đồ họa'          : 'Do_Hoa',
    'do hoa'          : 'Do_Hoa',
    'mỏng nhẹ'        : 'Mong_Nhe',
    'mong nhe'        : 'Mong_Nhe',
    'laptop'          : 'Pho_Thong',
}

def _vn_lower(s: str) -> str:
    """Lowercase + bỏ dấu tiếng Việt."""
    nfkd = unicodedata.normalize('NFKD', s)
    out  = ''.join(c for c in nfkd if not unicodedata.combining(c))
    out  = out.replace('đ', 'd').replace('Đ', 'D')
    return out.lower().strip()

def extract_nhu_cau(val) -> str:
    s = _vn_lower(_safe(val))
    for k, v in _NHU_CAU_MAP.items():
        if k in s:
            return v
    return 'Pho_Thong'


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 2 — CORE EXTRACTION PIPELINE
#  Áp dụng toàn bộ hàm trên → DataFrame chuẩn hóa (CORE_DF)
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

def build_core_df(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    Tầng 1 — Base Features Extraction.
    Trả về DataFrame với đúng CORE_COLS, mỗi cột đã được trích xuất sạch.
    """
    df = pd.DataFrame()

    df['product_name']   = df_raw['product_name'].apply(_safe)
    df['brand']          = df_raw.apply(
        lambda r: extract_brand(_safe(r['product_name']), _safe(r.get('brand', ''))),
        axis=1,
    )
    # shop_name: nếu có, giữ nguyên
    if 'shop_name' in df_raw.columns:
        df['shop_name']  = df_raw['shop_name'].apply(_safe)
    elif 'source_shop' in df_raw.columns:
        df['shop_name']  = df_raw['source_shop'].apply(_safe)
    else:
        df['shop_name']  = 'Unknown'

    df['price_num']      = df_raw['price'].apply(extract_price)
    df['cpu_model']      = df_raw['cpu'].apply(extract_cpu_model)
    df['cpu_brand']      = df_raw['cpu'].apply(extract_cpu_brand)
    df['vga_model']      = df_raw['vga'].apply(extract_vga_model)
    df['vga_type']       = df_raw['vga'].apply(extract_vga_type)
    df['ram_gb']         = df_raw['ram'].apply(extract_ram_gb)
    df['ram_type']       = df_raw.apply(
        lambda r: extract_ram_type(str(r.get('loai_ram','')) + ' ' + str(r.get('ram',''))),
        axis=1,
    )
    df['ssd_gb']         = df_raw['ssd'].apply(extract_ssd_gb)
    df['screen_inch']    = df_raw['man_hinh'].apply(extract_screen_inch)
    df['screen_panel']   = df_raw['man_hinh'].apply(extract_screen_panel)
    df['screen_resolution'] = df_raw['man_hinh'].apply(extract_screen_res)
    df['refresh_hz']     = df_raw.apply(
        lambda r: extract_refresh_hz(
            _safe(r.get('tan_so_quet', '')),
            _safe(r.get('man_hinh', '')),
        ),
        axis=1,
    )
    df['weight_kg']      = df_raw['can_nang'].apply(extract_weight_kg)
    df['nhu_cau']        = df_raw['nhu_cau'].apply(_safe)
    df['nhu_cau_clean']  = df_raw['nhu_cau'].apply(extract_nhu_cau)

    # Giữ lại chỉ đúng thứ tự CORE_COLS
    for col in CORE_COLS:
        if col not in df.columns:
            df[col] = np.nan
    return df[CORE_COLS]


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 3 — K-MEANS READY
#  Theo tài liệu mục 2: chỉ số, Median Imputation, Z-score (StandardScaler)
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

KMEANS_NUM_COLS = ['price_num', 'ram_gb', 'ssd_gb', 'weight_kg']

def build_kmeans_df(core_df: pd.DataFrame) -> tuple[pd.DataFrame, StandardScaler]:
    """
    Đầu ra K-Means:
      • Chỉ các cột số KMEANS_NUM_COLS
      • Median Imputation (tránh bóp méo phân phối)
      • Z-score Normalization (StandardScaler) — bắt buộc theo tài liệu
    """
    df = core_df[KMEANS_NUM_COLS].copy()

    # Median Imputation
    for col in KMEANS_NUM_COLS:
        median_val = df[col].median()
        n_filled   = df[col].isna().sum()
        df[col]    = df[col].fillna(median_val)
        if n_filled:
            print(f"    [Median Imputation] {col}: điền {n_filled} ô NaN → {median_val:.2f}")

    # Z-score Normalization
    scaler   = StandardScaler()
    arr      = scaler.fit_transform(df[KMEANS_NUM_COLS])
    df_scaled = pd.DataFrame(
        arr,
        columns=[f"{c}_scaled" for c in KMEANS_NUM_COLS],
        index=df.index,
    )

    # Giữ cả bản gốc + bản scaled để tiện debug
    df_out = pd.concat([df, df_scaled], axis=1)
    return df_out, scaler


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 4 — CATBOOST / LIGHTGBM READY
#  Theo tài liệu mục 2: Mixed Data, IN HOA, NaN→"Unknown", KHÔNG Scaling
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

CAT_NUM_COLS = ['price_num', 'ram_gb', 'ssd_gb', 'weight_kg', 'refresh_hz', 'screen_inch']
CAT_STR_COLS = ['brand', 'cpu_model', 'cpu_brand', 'vga_model', 'vga_type',
                'ram_type', 'screen_panel', 'screen_resolution', 'nhu_cau_clean']

def build_catboost_df(core_df: pd.DataFrame) -> pd.DataFrame:
    """
    Đầu ra CatBoost / LightGBM:
      • Biến số   → Median Imputation (giữ nguyên độ lớn, KHÔNG Scaling)
      • Biến chữ  → IN HOA + NaN → "UNKNOWN"
      • Trả về flag 'cat_features' list để khai báo với CatBoost
    """
    df = core_df.copy()

    # Biến số — Median Imputation, KHÔNG scale
    for col in CAT_NUM_COLS:
        if col in df.columns:
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val)

    # Biến chữ — IN HOA + điền Unknown
    for col in CAT_STR_COLS:
        if col in df.columns:
            df[col] = (
                df[col]
                .apply(_safe)
                .str.strip()
                .str.upper()
                .replace({'': 'UNKNOWN', 'NAN': 'UNKNOWN'})
            )
            df[col] = df[col].fillna('UNKNOWN')

    # product_name, shop_name → giữ nguyên (dùng cho Record Linkage)
    df['product_name'] = df['product_name'].apply(_safe)
    df['shop_name']    = df['shop_name'].apply(_safe)

    # Ghi chú cat_features để người dùng khai báo với CatBoost
    print(f"\n    [CatBoost] cat_features = {CAT_STR_COLS}")

    return df


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 5 — RECORD LINKAGE READY
#  Theo tài liệu mục 2: lowercase, stopwords removal, character stripping
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

def build_recordlinkage_df(core_df: pd.DataFrame) -> pd.DataFrame:
    """
    Đầu ra Record Linkage (so sánh giá chéo giữa các nhà bán lẻ):
      • product_name → lowercase + xoá stopwords + xoá ký tự đặc biệt
      • shop_name    → lowercase + strip
      • price_num    → float (đã sạch)
      • brand        → lowercase
    """
    df = pd.DataFrame()
    df['product_name_raw']    = core_df['product_name']
    df['product_name_clean']  = core_df['product_name'].apply(
        lambda v: _remove_noise(_safe(v))
    )
    df['brand']               = core_df['brand'].str.lower().str.strip()
    df['shop_name']           = core_df['shop_name'].str.lower().str.strip()
    df['price_num']           = core_df['price_num']

    # Thêm key chuỗi ngắn để fuzzy matching: "brand + cpu_model + ram_gb + ssd_gb"
    df['match_key'] = (
        core_df['brand'].fillna('').str.lower() + ' ' +
        core_df['cpu_model'].fillna('').str.lower() + ' ' +
        core_df['ram_gb'].fillna(0).astype(int).astype(str) + 'gb ' +
        core_df['ssd_gb'].fillna(0).astype(int).astype(str) + 'gb'
    ).str.strip()
    df['match_key'] = df['match_key'].apply(lambda v: re.sub(r'\s+', ' ', v))

    return df


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 6 — FILL RATE REPORT
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

def print_fill_rate(df: pd.DataFrame, label: str, n_src: int | None = None):
    n   = len(df)
    src = n_src or n
    W   = 72
    print(f"\n{'═'*W}")
    print(f"  📋  FILL RATE — {label}")
    print(f"      Rows: {n:,}  |  Source: {src:,}")
    print(f"{'═'*W}")
    print(f"  {'CỘT':<28} {'FILL%':>7}  {'FILLED':>7}  {'MISS':>6}  BAR")
    print(f"{'─'*W}")
    for col in df.columns:
        filled  = int(df[col].notna().sum())
        miss    = n - filled
        rate    = filled / n * 100 if n else 0
        bar     = '█' * int(rate / 5) + '░' * (20 - int(rate / 5))
        tag     = '✔' if rate >= 80 else ('⚠' if rate >= 40 else '✗')
        print(f"  {tag} {col:<26}  {rate:>6.1f}%  {filled:>7,}  {miss:>6,}  {bar}")
    print(f"{'═'*W}")


# =============================================================================
# ══════════════════════════════════════════════════════════════════════════════
#  BLOCK 7 — MAIN RUNNER
# ══════════════════════════════════════════════════════════════════════════════
# =============================================================================

def run_pipeline(
    input_path: str,
    output_dir: str,
    report    : bool = True,
) -> dict[str, pd.DataFrame]:
    """
    Chạy toàn bộ pipeline: Load → Extract → [KMeans | CatBoost | RecordLinkage]
    Lưu 3 file CSV đầu ra + 1 file core đầy đủ.
    """
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'━'*72}")
    print(f"  🔧  LAPTOP PREPROCESSING PIPELINE")
    print(f"  Input  : {input_path.name}")
    print(f"  Output : {output_dir}")
    print(f"{'━'*72}")

    # ── Load ──────────────────────────────────────────────────────────────────
    df_raw = pd.read_csv(str(input_path), low_memory=False)
    print(f"\n  📂 Đọc dữ liệu gốc: {df_raw.shape[0]:,} dòng × {df_raw.shape[1]} cột")

    # ── BLOCK 2: Core extraction ──────────────────────────────────────────────
    print("\n  ⚙️   BLOCK 2 — Trích xuất đặc trưng cốt lõi (Base Features)...")
    core_df = build_core_df(df_raw)

    # ── BLOCK 3: K-Means ──────────────────────────────────────────────────────
    print("\n  📐  BLOCK 3 — K-Means: Median Imputation + StandardScaler...")
    km_df, scaler = build_kmeans_df(core_df)

    # ── BLOCK 4: CatBoost ─────────────────────────────────────────────────────
    print("\n  🌲  BLOCK 4 — CatBoost/LightGBM: Mixed Data, IN HOA, UNKNOWN...")
    cat_df = build_catboost_df(core_df)

    # ── BLOCK 5: Record Linkage ───────────────────────────────────────────────
    print("\n  🔗  BLOCK 5 — Record Linkage: Chuỗi sạch + match_key...")
    rl_df = build_recordlinkage_df(core_df)

    # ── Report ────────────────────────────────────────────────────────────────
    if report:
        print_fill_rate(core_df,  "CORE DataFrame (sau extraction)",  len(df_raw))
        print_fill_rate(km_df,    "K-Means Ready",                    len(df_raw))
        print_fill_rate(cat_df,   "CatBoost/LightGBM Ready",          len(df_raw))
        print_fill_rate(rl_df,    "Record Linkage Ready",             len(df_raw))

    # ── Save ──────────────────────────────────────────────────────────────────
    paths = {
        "core"        : output_dir / "laptop_core.csv",
        "kmeans"      : output_dir / "laptop_kmeans_ready.csv",
        "catboost"    : output_dir / "laptop_catboost_ready.csv",
        "recordlinkage": output_dir / "laptop_recordlinkage_ready.csv",
    }
    enc = "utf-8-sig"
    core_df.to_csv(str(paths["core"]),          index=False, encoding=enc)
    km_df.to_csv(str(paths["kmeans"]),           index=False, encoding=enc)
    cat_df.to_csv(str(paths["catboost"]),        index=False, encoding=enc)
    rl_df.to_csv(str(paths["recordlinkage"]),    index=False, encoding=enc)

    print(f"\n{'─'*72}")
    print(f"  💾  Đầu ra ({len(df_raw):,} rows → mỗi file):")
    for key, p in paths.items():
        print(f"      [{key:<14}] → {p.name}")

    print(f"\n  ✅  Pipeline hoàn tất!\n{'━'*72}\n")
    return {"core": core_df, "kmeans": km_df, "catboost": cat_df, "rl": rl_df}


# =============================================================================
#  CLI
# =============================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog        = "laptop_pipeline.py",
        description = "Tiền xử lý & chuẩn hóa dữ liệu Laptop → 3 đầu ra ML-ready",
    )
    parser.add_argument("--input",  default=INPUT_PATH,  help="Đường dẫn file CSV đầu vào")
    parser.add_argument("--output", default=OUTPUT_DIR,  help="Thư mục lưu kết quả")
    parser.add_argument("--report", action="store_true", help="In báo cáo fill rate chi tiết")
    parser.add_argument("--no-report", dest="report", action="store_false")
    parser.set_defaults(report=True)
    args = parser.parse_args()

    run_pipeline(
        input_path = args.input,
        output_dir = args.output,
        report     = args.report,
    )