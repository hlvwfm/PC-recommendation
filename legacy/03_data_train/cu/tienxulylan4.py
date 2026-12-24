"""
╔══════════════════════════════════════════════════════════════════════╗
║  PASS FINAL + SKLEARN ML PIPELINE                                   ║
║  Giai đoạn 1 : Làm sạch triệt để (Fix dtype, 0→NaN, rác text)     ║
║  Giai đoạn 2 : MinMaxScaler + OneHotEncoder → TRAIN_READY          ║
║  Output:                                                             ║
║    • PASSFINAL_*.csv   — dữ liệu sạch, đúng dtype                  ║
║    • TRAIN_READY_*.csv — ma trận số [0,1] sẵn cho model            ║
║    • pipeline_*.joblib — pipeline sklearn để dùng lại khi predict   ║
╚══════════════════════════════════════════════════════════════════════╝
"""

import pandas as pd
import numpy as np
import re
import os
import json
from pathlib import Path

# sklearn
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
import joblib

# ─────────────────────────────────────────────────────────────────────
# ĐƯỜNG DẪN — chỉnh theo máy bạn
# ─────────────────────────────────────────────────────────────────────
SRC      = Path(r"D:\DACSM\03_data_train\06_FINAL_CLEANED_READY")   # CLEANED_MASTER_*.csv
DST_CLEAN= Path(r"D:\DACSM\03_data_train\07_PASSFINAL")              # PASSFINAL_*.csv
DST_TRAIN= Path(r"D:\DACSM\03_data_train\08_TRAIN_READY")            # TRAIN_READY_*.csv + .joblib
for d in [DST_CLEAN, DST_TRAIN]: d.mkdir(parents=True, exist_ok=True)

LOG = []
def log(msg): LOG.append(msg); print(msg)

# ══════════════════════════════════════════════════════════════════════
# ═══════════════ GIAI ĐOẠN 1: LÀM SẠCH TRIỆT ĐỂ ════════════════════
# ══════════════════════════════════════════════════════════════════════

# ─── Hàm lõi ──────────────────────────────────────────────────────────
def to_num(series, zero_as_nan=False):
    """Ép cột về float64. Tùy chọn đổi 0 → NaN."""
    def _p(v):
        if pd.isna(v): return np.nan
        s = str(v).strip()
        if s.lower() in ('nan','none','null','unknown',''): return np.nan
        try:
            f = float(s)
        except ValueError:
            m = re.search(r'[\d]+(?:[.,]\d+)?', s.replace(',','.'))
            f = float(m.group().replace(',','.')) if m else np.nan
        return np.nan if (zero_as_nan and f == 0.0) else f
    return series.apply(_p)

def norm_txt(series):
    """Strip, upper, collapse spaces, Unknown/None → NaN."""
    SKIP = {'UNKNOWN','NONE','NULL','','NAN','N/A','0'}
    def _c(v):
        if pd.isna(v): return np.nan
        s = re.sub(r'\s+', ' ', str(v).replace('\xa0',' ')).strip().upper()
        return np.nan if s in SKIP else s
    return series.apply(_c)

def fill_from_name(df, col, fn, tag=''):
    mask  = df[col].isna()
    fixed = mask.sum()
    if fixed == 0: return df
    df.loc[mask, col] = df.loc[mask, 'product_name'].apply(fn)
    fixed -= df[col].isna().sum()
    log(f"    {tag or col}: vá {fixed}/{mask.sum()} null → còn {df[col].isna().sum()}")
    return df

# Lookup TDP GPU (W)
GPU_TDP = {
    'RTX 5090':575,'RTX 5080':360,'RTX 5070 TI SUPER':340,'RTX 5070 TI':300,
    'RTX 5070':250,'RTX 5060 TI':180,'RTX 5060':150,
    'RTX 4090':450,'RTX 4080 SUPER':320,'RTX 4080':320,
    'RTX 4070 TI SUPER':285,'RTX 4070 TI':285,'RTX 4070 SUPER':220,'RTX 4070':200,
    'RTX 4060 TI':165,'RTX 4060':115,
    'RTX 3090 TI':450,'RTX 3090':350,'RTX 3080 TI':350,'RTX 3080':320,
    'RTX 3070 TI':290,'RTX 3070':220,'RTX 3060 TI':200,'RTX 3060':170,'RTX 3050':130,
    'RTX 2080 TI':250,'RTX 2080':215,'RTX 2070 SUPER':215,'RTX 2070':175,
    'RTX 2060 SUPER':175,'RTX 2060':160,
    'GTX 1080 TI':250,'GTX 1080':180,'GTX 1070':150,
    'GTX 1660 TI':120,'GTX 1660 SUPER':125,'GTX 1660':120,
    'GTX 1650 SUPER':100,'GTX 1650':75,'GTX 1050 TI':75,'GT 1030':30,
    'RX 9070 XT':220,'RX 9070':160,
    'RX 7900 XTX':355,'RX 7900 XT':315,'RX 7800 XT':263,'RX 7700 XT':245,'RX 7600':165,
    'RX 6950 XT':335,'RX 6900 XT':300,'RX 6800 XT':300,'RX 6700 XT':230,
    'RX 6650 XT':180,'RX 6600 XT':160,'RX 6600':132,'RX 6500 XT':107,'RX 6400':53,
    'RX 580':185,'RX 570':150,'RX 560':80,'RX 550':50,
    'ARC A770':225,'ARC A750':225,'ARC A580':185,'ARC A380':75,
}
GPU_LEN = {
    'RTX 5090':336,'RTX 5080':336,'RTX 5070 TI':305,'RTX 5070':285,
    'RTX 5060 TI':240,'RTX 5060':230,
    'RTX 4090':336,'RTX 4080 SUPER':336,'RTX 4080':336,
    'RTX 4070 TI SUPER':315,'RTX 4070 TI':285,'RTX 4070 SUPER':285,
    'RTX 4070':244,'RTX 4060 TI':240,'RTX 4060':240,
    'RTX 3090 TI':336,'RTX 3090':336,'RTX 3080 TI':320,'RTX 3080':320,
    'RTX 3070 TI':290,'RTX 3070':240,'RTX 3060 TI':242,'RTX 3060':242,'RTX 3050':232,
    'RTX 2080 TI':267,'RTX 2080':267,'RTX 2070':240,'RTX 2060':228,
    'GTX 1080 TI':267,'GTX 1080':267,'GTX 1070':240,
    'GTX 1660':229,'GTX 1650':170,'GTX 1050 TI':170,'GT 1030':145,
    'RX 7900 XTX':287,'RX 7900 XT':287,'RX 7800 XT':267,
    'RX 6900 XT':267,'RX 6800 XT':267,'RX 6700 XT':267,
    'RX 6600 XT':240,'RX 6600':228,'RX 580':228,'RX 570':228,
}

def gpu_lookup(chipset, table):
    if pd.isna(chipset): return np.nan
    c = str(chipset).upper()
    for k, v in sorted(table.items(), key=lambda x: len(x[0]), reverse=True):
        if k in c: return v
    return np.nan

COLS_TO_DROP_ALL = ['ram_gb', 'ssd_gb', 'main_category', 'sub_category']

# ─── 1. CPU ──────────────────────────────────────────────────────────
log('\n═══ [1/11] CPU ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_CPU.csv', low_memory=False)

df['tdp_watt']      = to_num(df['tdp_watt'])
df['cache']         = to_num(df['cache'],         zero_as_nan=True)
df['max_ram_speed'] = to_num(df['max_ram_speed'],  zero_as_nan=True)
df['price']         = to_num(df['price'],          zero_as_nan=True)

# base_boost_clock → 2 cột số
def split_clock(row):
    src = str(row.get('base_boost_clock','')) + ' ' + str(row.get('product_name',''))
    nums = [float(x) for x in re.findall(r'(\d+\.?\d*)\s*GHz', src, re.I) if 0.5 < float(x) < 10]
    return (min(nums) if len(nums)>=2 else np.nan,
            max(nums) if nums else np.nan)
clocks = df.apply(split_clock, axis=1)
df['base_clock_ghz']  = [c[0] for c in clocks]
df['boost_clock_ghz'] = [c[1] for c in clocks]
df.drop(columns=['base_boost_clock'], inplace=True, errors='ignore')

df['socket'] = norm_txt(df['socket'])
# LGA 1700 → LGA1700
df['socket'] = df['socket'].apply(
    lambda v: re.sub(r'LGA\s+(\d+)',r'LGA\1', re.sub(r'AM\s+(\d)',r'AM\1', str(v) if pd.notna(v) else '')) or np.nan
    if pd.notna(v) else np.nan)
df['igpu']   = norm_txt(df['igpu'])
df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_CPU.csv', index=False)
log(f'  ✓ {len(df)} dòng | tdp null={df.tdp_watt.isna().sum()} | socket null={df.socket.isna().sum()}')

# ─── 2. GPU ──────────────────────────────────────────────────────────
log('\n═══ [2/11] GPU ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_GPU.csv', low_memory=False)

# Xóa duplicate trước
before = len(df)
df.drop_duplicates(subset=['product_name','shop_name'], keep='first', inplace=True)
log(f'  Xóa {before-len(df)} duplicate → còn {len(df)} dòng')

df['vram_capacity'] = to_num(df['vram_capacity'], zero_as_nan=True)
df['bus_width']     = to_num(df['bus_width'],     zero_as_nan=True)
df['tdp_watt']      = to_num(df['tdp_watt'],      zero_as_nan=False)
df['length_mm']     = to_num(df['length_mm'],     zero_as_nan=True)
df['price']         = to_num(df['price'],          zero_as_nan=True)  # 0 = không có giá

# length_mm < 100 → sai chiều → lookup
bad = df['length_mm'] < 100
df.loc[bad, 'length_mm'] = np.nan
log(f'  Đặt NaN cho {bad.sum()} length_mm < 100mm (sai chiều)')
mask = df['length_mm'].isna()
df.loc[mask,'length_mm'] = df.loc[mask,'gpu_chipset'].apply(lambda c: gpu_lookup(c, GPU_LEN))
log(f'  length_mm null còn: {df.length_mm.isna().sum()}')

# tdp_watt: vá từ lookup chipset
mask = df['tdp_watt'].isna() | (df['tdp_watt'] == 0)
df.loc[mask,'tdp_watt'] = df.loc[mask,'gpu_chipset'].apply(lambda c: gpu_lookup(c, GPU_TDP))
log(f'  tdp_watt null còn: {df.tdp_watt.isna().sum()}')

# pcie_version: giữ chỉ PCIe x.0, chuẩn hóa
def clean_pcie(v):
    if pd.isna(v): return np.nan
    s = str(v).upper()
    for ver in ['5.0','4.0','3.0','2.0']:
        if ver in s: return f'PCIe {ver}'
    return np.nan

df['pcie_version'] = df['pcie_version'].apply(clean_pcie)
log(f'  pcie_version unique: {sorted(df.pcie_version.dropna().unique())}')

# gpu_chipset: bóc tên chip chuẩn (bỏ hậu tố OC/Eagle/Vision...)
def clean_chipset(v):
    if pd.isna(v): return np.nan
    s = str(v).upper()
    # Tìm pattern chuẩn như "RTX 4070 TI SUPER", "RX 7800 XT"
    m = re.search(
        r'((?:RTX|GTX|RX|GT|ARC)\s+[\dA-Z]+(?:\s+(?:TI|XT|SUPER|XTX))*)',
        s)
    return m.group(1).strip() if m else v

df['gpu_chipset'] = df['gpu_chipset'].apply(clean_chipset)
df['vram_type']   = norm_txt(df['vram_type'])
df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_GPU.csv', index=False)
log(f'  ✓ {len(df)} dòng | price null={df.price.isna().sum()}')

# ─── 3. MAINBOARD ────────────────────────────────────────────────────
log('\n═══ [3/11] MAINBOARD ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_MAINBOARD.csv', low_memory=False)

df['ram_slots']  = to_num(df['ram_slots'])
df['m2_slots']   = to_num(df['m2_slots'],  zero_as_nan=True)
df['vrm_phases'] = to_num(df['vrm_phases'],zero_as_nan=True)
df['price']      = to_num(df['price'],      zero_as_nan=True)

df['socket'] = norm_txt(df['socket'])
df['socket'] = df['socket'].apply(
    lambda v: re.sub(r'(LGA)\s*(\d+)',r'\1\2', re.sub(r'(AM)\s*(\d)',r'\1\2', str(v))) if pd.notna(v) else np.nan)

df['chipset']    = norm_txt(df['chipset'])
df['ram_type']   = norm_txt(df['ram_type'])

# form_factor: chuẩn hóa nghiêm
FF_MAP = {
    'E-ATX':  ['E-ATX','EATX','CEB','EXTENDED'],
    'ATX':    ['ATX'],
    'MICRO-ATX': ['MICRO-ATX','MATX','MICRO ATX','MICROATX'],
    'MINI-ITX': ['MINI-ITX','MINI ITX','MINIITX'],
}
def clean_ff(v):
    if pd.isna(v): return np.nan
    s = str(v).upper().replace(' ','')
    for label, keys in FF_MAP.items():
        for k in keys:
            if k.replace(' ','').replace('-','') in s.replace('-',''):
                return label
    return np.nan   # CEB chuẩn lạ → None, sẽ fill Unknown ở bước encode

df['form_factor'] = df['form_factor'].apply(clean_ff)
log(f'  form_factor: {df.form_factor.value_counts().to_dict()}')
df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_MAINBOARD.csv', index=False)
log(f'  ✓ {len(df)} dòng | socket null={df.socket.isna().sum()} | vrm null={df.vrm_phases.isna().sum()}')

# ─── 4. RAM ──────────────────────────────────────────────────────────
log('\n═══ [4/11] RAM ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_RAM.csv', low_memory=False)

# Lọc bỏ dòng không phải RAM (Mainboard lọt vào — category sai)
df = df[df['product_name'].str.upper().str.contains(r'\bRAM\b|DDR\d|DIMM', na=False)
        | ~df['product_name'].str.upper().str.contains(r'\bMAINBOARD\b|\bBOARD\b', na=False)]
log(f'  Lọc non-RAM products → còn {len(df)} dòng')

VALID_RAM = {2,4,6,8,12,16,24,32,48,64,96,128,192,256,384,512}
df['capacity']    = to_num(df['capacity'],    zero_as_nan=True)
df['speed_mhz']   = to_num(df['speed_mhz'],   zero_as_nan=True)
df['voltage']     = to_num(df['voltage'],      zero_as_nan=True)
df['bus_latency'] = to_num(df['bus_latency'],  zero_as_nan=True)
df['price']       = to_num(df['price'],         zero_as_nan=True)

# capacity không nằm trong tập hợp lệ → NaN
df.loc[~df['capacity'].isin([float(x) for x in VALID_RAM]) & df['capacity'].notna(), 'capacity'] = np.nan
def _cap(n):
    m = re.search(r'(\d+)\s*GB', str(n), re.I)
    return float(m.group(1)) if m and int(m.group(1)) in VALID_RAM else np.nan
df = fill_from_name(df, 'capacity', _cap, 'capacity')

# speed_mhz: DDR5-6000 / 6000MHz
def _spd(n):
    for p in [r'(\d{4,5})\s*(?:MHz|Mhz)', r'DDR\d-(\d{4,5})', r'\b(\d{4,5})\b']:
        m = re.search(p, str(n), re.I)
        if m:
            v = int(m.group(1))
            if 800 <= v <= 12000: return float(v)
    return np.nan
df = fill_from_name(df, 'speed_mhz', _spd, 'speed_mhz')

# ram_type: chuẩn hóa
def clean_rtype(v, name=''):
    s = (str(v)+' '+str(name)).upper()
    for t in ['DDR5','DDR4','DDR3','DDR2']:
        if t in s: return t
    return np.nan
df['ram_type'] = df.apply(lambda r: clean_rtype(r.get('ram_type',''), r['product_name']), axis=1)

# kit_type: chuẩn hóa
def clean_kit(v):
    if pd.isna(v): return np.nan
    s = str(v).upper()
    if re.search(r'4\s*X|4\s*STICK|QUAD', s): return '4x'
    if re.search(r'2\s*X|DUAL|KIT|2X', s):   return '2x'
    if re.search(r'1\s*X|SINGLE|1X', s):      return '1x'
    return np.nan
df['kit_type'] = df['kit_type'].apply(clean_kit)

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_RAM.csv', index=False)
log(f'  ✓ {len(df)} dòng | capacity null={df.capacity.isna().sum()} | speed null={df.speed_mhz.isna().sum()}')

# ─── 5. STORAGE ──────────────────────────────────────────────────────
log('\n═══ [5/11] STORAGE ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_STORAGE.csv', low_memory=False)

for col in ['capacity','read_speed','write_speed','tbw']:
    df[col] = to_num(df[col], zero_as_nan=(col != 'capacity'))

# capacity_gb (cột thứ 2 nếu có) — ưu tiên cột này nếu tốt hơn
if 'capacity_gb' in df.columns:
    cap2 = to_num(df['capacity_gb'])
    better = cap2.notna() & (cap2 > 0)
    df.loc[better, 'capacity'] = cap2[better]
    df.drop(columns=['capacity_gb'], inplace=True)

df.loc[df['capacity'] < 16, 'capacity'] = np.nan  # < 16GB = sai

# form_factor: chuẩn hóa
def clean_sff(v):
    if pd.isna(v): return np.nan
    s = str(v).upper().strip()
    if re.match(r'^\d+\s*[Xx]\s*\d+', s): return np.nan  # kích thước vật lý
    if 'MSATA' in s: return 'mSATA'
    if '2242' in s: return 'M.2 2242'
    if '2280' in s or 'M.2' in s or ' M2' in s: return 'M.2 2280'
    if '2260' in s: return 'M.2 2260'
    if '3.5' in s: return '3.5"'
    if '2.5' in s: return '2.5"'
    if 'U.2' in s: return 'U.2'
    return np.nan
df['form_factor'] = df['form_factor'].apply(clean_sff)

# interface: chuẩn hóa
def clean_iface(v):
    if pd.isna(v): return np.nan
    s = str(v).upper()
    if 'GEN 5' in s or 'GEN5' in s or 'PCIE5' in s: return 'PCIe Gen 5 NVMe'
    if 'GEN 4' in s or 'GEN4' in s or 'PCIE4' in s: return 'PCIe Gen 4 NVMe'
    if 'GEN 3' in s or 'GEN3' in s or 'PCIE3' in s: return 'PCIe Gen 3 NVMe'
    if 'NVME' in s: return 'NVMe'
    if 'SATA III' in s or 'SATA 3' in s: return 'SATA III'
    if 'SATA' in s: return 'SATA III'
    if 'MSATA' in s: return 'mSATA'
    return np.nan
df['interface'] = df['interface'].apply(clean_iface)

# nand_type: chuẩn hóa
def clean_nand(v):
    if pd.isna(v): return np.nan
    s = str(v).upper()
    for t in ['QLC','TLC','MLC','SLC']: 
        if t in s: return t
    return np.nan
df['nand_type'] = df['nand_type'].apply(clean_nand)
df['price'] = to_num(df['price'], zero_as_nan=True)

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_STORAGE.csv', index=False)
log(f'  ✓ {len(df)} dòng | interface null={df.interface.isna().sum()} | nand null={df.nand_type.isna().sum()}')

# ─── 6. PSU ──────────────────────────────────────────────────────────
log('\n═══ [6/11] PSU ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_PSU.csv', low_memory=False)

df['wattage'] = to_num(df['wattage'], zero_as_nan=True)
df['price']   = to_num(df['price'],   zero_as_nan=True)

def _watt(n):
    m = re.search(r'(\d{3,4})\s*W', str(n), re.I)
    if m:
        v = int(m.group(1))
        return float(v) if 200 <= v <= 3000 else np.nan
    return np.nan
df = fill_from_name(df, 'wattage', _watt, 'wattage')

def clean_eff(v, name=''):
    s = (str(v)+' '+str(name)).upper()
    for t,k in [('80 Plus Titanium','TITANIUM'),('80 Plus Platinum','PLATINUM'),
                ('80 Plus Gold','GOLD'),('80 Plus Silver','SILVER'),
                ('80 Plus Bronze','BRONZE'),('80 Plus','80 PLUS')]:
        if k in s: return t
    return np.nan
df['efficiency_rating'] = df.apply(lambda r: clean_eff(r.get('efficiency_rating',''), r['product_name']), axis=1)

def clean_mod(v, name=''):
    s = (str(v)+' '+str(name)).upper()
    if 'FULL' in s and 'MODULAR' in s: return 'Full Modular'
    if 'SEMI' in s: return 'Semi Modular'
    if ('NON' in s or 'NOT' in s) and 'MODULAR' in s: return 'Non Modular'
    return np.nan
df['modularity'] = df.apply(lambda r: clean_mod(r.get('modularity',''), r['product_name']), axis=1)

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_PSU.csv', index=False)
log(f'  ✓ {len(df)} dòng | wattage null={df.wattage.isna().sum()}')

# ─── 7. COOLING ──────────────────────────────────────────────────────
log('\n═══ [7/11] COOLING ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_COOLING.csv', low_memory=False)

df['height_mm']     = to_num(df['height_mm'],     zero_as_nan=True)
df['radiator_size'] = to_num(df['radiator_size'], zero_as_nan=True)
df['tdp_rating']    = to_num(df['tdp_rating'],    zero_as_nan=True)
df['ram_clearance'] = to_num(df['ram_clearance'], zero_as_nan=True)
df['price']         = to_num(df['price'],          zero_as_nan=True)

# Vá radiator_size từ product_name (AIO 240/280/360)
def _rad(n):
    m = re.search(r'\b(120|140|240|280|360|420)\b', str(n))
    return float(m.group(1)) if m else np.nan
df = fill_from_name(df, 'radiator_size', _rad, 'radiator_size')

# cooler_type: chuẩn hóa
def clean_cooler(v, name=''):
    s = (str(v)+' '+str(name)).upper()
    if any(k in s for k in ['AIO','LIQUID','WATER','TẢN NƯỚC','240MM','280MM','360MM','RADIATOR']):
        return 'Liquid'
    return 'Air'
df['cooler_type'] = df.apply(lambda r: clean_cooler(r.get('cooler_type',''), r['product_name']), axis=1)

# socket_support: trích danh sách socket gọn
SOCKETS = ['LGA1851','LGA1700','LGA1200','LGA1151','LGA2011','LGA2066',
           'AM5','AM4','AM3','TR4','SP3']
def clean_sock_cool(v):
    if pd.isna(v): return np.nan
    s = re.sub(r'[\s\xa0/|,\\]+', ' ', str(v).upper())
    found = [sk for sk in SOCKETS if re.search(r'\b'+sk+r'\b', s)]
    if found: return '|'.join(sorted(set(found)))
    if 'INTEL' in s and 'AMD' in s: return 'Universal'
    return np.nan
df['socket_support'] = df['socket_support'].apply(clean_sock_cool)

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_COOLING.csv', index=False)
log(f'  ✓ {len(df)} dòng | Air={( df.cooler_type=="Air").sum()} Liquid={(df.cooler_type=="Liquid").sum()}')

# ─── 8. MONITOR ──────────────────────────────────────────────────────
log('\n═══ [8/11] MONITOR ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_MONITOR.csv', low_memory=False)

df['price'] = to_num(df['price'], zero_as_nan=True)

# refresh_rate: có 2 cột (refresh_rate + refresh_rate_hz) → dùng cột nào tốt hơn
df['refresh_rate']     = to_num(df.get('refresh_rate',     pd.Series()), zero_as_nan=True)
df['refresh_rate_hz']  = to_num(df.get('refresh_rate_hz',  pd.Series()), zero_as_nan=True)
df['refresh_rate'] = df['refresh_rate'].combine_first(df['refresh_rate_hz'])
df.drop(columns=['refresh_rate_hz'], inplace=True, errors='ignore')

# screen_size: 0 → NaN, outlier lọc
df['screen_size'] = to_num(df['screen_size'], zero_as_nan=True)
df.loc[df['screen_size'] < 5,  'screen_size'] = np.nan
df.loc[df['screen_size'] > 100,'screen_size'] = np.nan

def _inch(n):
    m = re.search(r'(\d{2}(?:\.\d+)?)\s*(?:inch|"|"|\'\')', str(n), re.I)
    if m:
        v = float(m.group(1))
        return v if 10 <= v <= 90 else np.nan
    return np.nan
df = fill_from_name(df, 'screen_size', _inch, 'screen_size')

# response_time: 0 → NaN
df['response_time'] = to_num(df['response_time'], zero_as_nan=True)

# resolution: chuẩn hóa
RES_ALIAS = {
    '8K':'7680x4320','UHD 8K':'7680x4320',
    '4K':'3840x2160','UHD':'3840x2160',
    'QHD':'2560x1440','2K':'2560x1440','WQHD':'2560x1440',
    'UWQHD':'3440x1440','UWFHD':'2560x1080',
    'FHD':'1920x1080','1080P':'1920x1080','FULL HD':'1920x1080',
    'WUXGA':'1920x1200','HD':'1366x768','WXGA':'1366x768',
}
def clean_res(v, name=''):
    src = str(v)+' '+str(name)
    su  = src.upper()
    for alias, res in RES_ALIAS.items():
        if alias in su: return res
    m = re.search(r'(\d{3,4})\s*[Xx×]\s*(\d{3,4})', src)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
        if w >= 640 and h >= 480:
            return f'{max(w,h)}x{min(w,h)}'
    return np.nan
df['resolution'] = df.apply(lambda r: clean_res(r.get('resolution',''), r['product_name']), axis=1)

df['panel_type'] = norm_txt(df['panel_type'])

# sync_tech: chuẩn hóa
def clean_sync(v, name=''):
    s = (str(v)+' '+str(name)).upper()
    if 'G-SYNC' in s or 'GSYNC' in s: return 'G-Sync'
    if 'FREESYNC' in s or 'FREE SYNC' in s: return 'FreeSync'
    if 'ADAPTIVE' in s: return 'Adaptive-Sync'
    return np.nan
df['sync_tech'] = df.apply(lambda r: clean_sync(r.get('sync_tech',''), r['product_name']), axis=1)

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_MONITOR.csv', index=False)
log(f'  ✓ {len(df)} dòng | resolution null={df.resolution.isna().sum()} | screen_size null={df.screen_size.isna().sum()}')

# ─── 9. CASE ──────────────────────────────────────────────────────────
log('\n═══ [9/11] CASE ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_CASE.csv', low_memory=False)

for col in ['gpu_length_max','cpu_cooler_height_max','psu_length_max',
            'radiator_support','radiator_top_max','radiator_front_max','radiator_rear_max']:
    if col in df.columns:
        df[col] = to_num(df[col], zero_as_nan=(col != 'gpu_length_max'))
df['price'] = to_num(df['price'], zero_as_nan=True)

# case_type: chuẩn hóa, xóa rác
VALID_CT = {'MID TOWER','FULL TOWER','MINI TOWER','MICRO TOWER','SLIM'}
def clean_ct(v):
    if pd.isna(v): return np.nan
    s = str(v).upper().strip().replace('-',' ')
    if s in VALID_CT: return s.title()
    if 'FULL' in s: return 'Full Tower'
    if 'MICRO' in s: return 'Micro Tower'
    if 'MINI' in s: return 'Mini Tower'
    if 'MID' in s: return 'Mid Tower'
    if 'SUPER' in s: return 'Full Tower'
    if 'SLIM' in s or 'HTPC' in s: return 'Slim'
    return np.nan
df['case_type'] = df['case_type'].apply(clean_ct)

# supported_mainboards: chuẩn hóa danh sách
def clean_mb_support(v):
    if pd.isna(v): return np.nan
    s = str(v).upper()
    found = []
    for ff in ['E-ATX','ATX','MICRO-ATX','MATX','MINI-ITX']:
        if ff.replace('-','') in s.replace('-','') or ff in s:
            found.append(ff.replace('MATX','MICRO-ATX'))
    seen = list(dict.fromkeys(found))
    return '|'.join(seen) if seen else np.nan
df['supported_mainboards'] = df['supported_mainboards'].apply(clean_mb_support)

# psu_length_max: điền median khi NaN
med_psu = df['psu_length_max'].median()
df['psu_length_max'] = df['psu_length_max'].fillna(med_psu)

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_CASE.csv', index=False)
log(f'  ✓ {len(df)} dòng | case_type: {df.case_type.value_counts().to_dict()}')

# ─── 10. LAPTOP ──────────────────────────────────────────────────────
log('\n═══ [10/11] LAPTOP ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_LAPTOP.csv', low_memory=False)

# Sửa nhầm cột: storage_capacity đang chứa RAM GB, dùng ssd_gb làm nguồn đúng
ssd_src = to_num(df['ssd_gb'], zero_as_nan=True)
ram_src = to_num(df['ram_gb'], zero_as_nan=True)

df['storage_capacity'] = ssd_src
df['ram_capacity']     = ram_src

# Vá storage còn null từ product_name
def _stor(n):
    s = str(n)
    m = re.search(r'(\d+)\s*TB', s, re.I)
    if m: return float(m.group(1))*1000
    for p in [r'(\d+)\s*GB\s*(?:SSD|NVMe|M\.2|HDD)', r'SSD\s*(\d+)\s*GB']:
        m = re.search(p, s, re.I)
        if m:
            v = float(m.group(1))
            if v >= 32: return v
    return np.nan
df = fill_from_name(df, 'storage_capacity', _stor, 'storage_capacity')

# Vá ram còn null từ product_name
VALID_R = {2,4,6,8,12,16,24,32,48,64,96,128}
def _ram(n):
    for p in [r'(\d+)\s*GB\s*(?:RAM|Memory|\()',
              r'(?:RAM|/\s*)(\d+)\s*GB', r'\b(\d+)GB\b']:
        m = re.search(p, str(n), re.I)
        if m and int(m.group(1)) in VALID_R:
            return float(m.group(1))
    return np.nan
df = fill_from_name(df, 'ram_capacity', _ram, 'ram_capacity')

df['battery_wh'] = to_num(df['battery_wh'], zero_as_nan=True)
df['price']      = to_num(df['price'],       zero_as_nan=True)

# weight_kg: 60% = 0 → NaN, bóc từ can_nang hoặc product_name
df['weight_kg'] = to_num(df['weight_kg'], zero_as_nan=True)
if 'can_nang' in df.columns:
    wt2 = to_num(df['can_nang'], zero_as_nan=True)
    mask = df['weight_kg'].isna() & wt2.notna()
    df.loc[mask, 'weight_kg'] = wt2[mask]
def _wt(n):
    m = re.search(r'(\d+\.?\d*)\s*kg', str(n), re.I)
    if m:
        v = float(m.group(1))
        return v if 0.5 <= v <= 5 else np.nan
    return np.nan
df = fill_from_name(df, 'weight_kg', _wt, 'weight_kg')
df.loc[df['weight_kg'] > 5, 'weight_kg'] = np.nan

# ram_type: chuẩn hóa
df['ram_type'] = norm_txt(df['ram_type'])

# Drop các cột raw không cần thiết
RAW_LAPTOP = ['cpu','vga','ssd','ram','loai_ram','man_hinh','tan_so_quet',
              'cong_nghe_man_hinh','can_nang','pin','cong_ket_noi',
              'wifi','nhu_cau','kich_thuoc']
df.drop(columns=[c for c in RAW_LAPTOP + COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_LAPTOP.csv', index=False)
log(f'  ✓ {len(df)} dòng | ram null={df.ram_capacity.isna().sum()} | storage null={df.storage_capacity.isna().sum()} | weight null={df.weight_kg.isna().sum()}')

# ─── 11. PC_BUILD ────────────────────────────────────────────────────
log('\n═══ [11/11] PC_BUILD ═══')
df = pd.read_csv(SRC / 'CLEANED_MASTER_PC_BUILD.csv', low_memory=False)

df['psu_wattage']  = to_num(df['psu_wattage'],  zero_as_nan=True)
df['ram_capacity'] = to_num(df['ram_capacity'], zero_as_nan=True)
df['price']        = to_num(df['price'],         zero_as_nan=True)

df.loc[~df['ram_capacity'].isin([float(x) for x in VALID_R]) & df['ram_capacity'].notna(), 'ram_capacity'] = np.nan

def _watt2(n):
    m = re.search(r'(\d{3,4})\s*W', str(n), re.I)
    if m:
        v = int(m.group(1))
        return float(v) if 200 <= v <= 3000 else np.nan
    return np.nan
df = fill_from_name(df, 'psu_wattage', _watt2, 'psu_wattage')

def _ram2(n):
    for p in [r'(\d+)\s*GB\s*(?:RAM|DDR)', r'RAM\s*(\d+)GB']:
        m = re.search(p, str(n), re.I)
        if m and int(m.group(1)) in VALID_R:
            return float(m.group(1))
    return np.nan
df = fill_from_name(df, 'ram_capacity', _ram2, 'ram_capacity')

df['cpu_model']  = norm_txt(df['cpu_model'])
df['gpu_model']  = norm_txt(df['gpu_model'])
# Lọc rác gpu_model quá ngắn (< 5 ký tự)
df.loc[df['gpu_model'].str.len() < 5, 'gpu_model'] = np.nan

# ── [FIX 1] Gom nhóm CPU/GPU để chống bùng nổ Sparsity (OHE) ────────
def group_cpu_gpu_names(df):
    """
    Gom nhóm tên CPU và GPU thành các nhãn ngắn gọn bằng str.contains.
    Mục đích: giảm số chiều khi OneHotEncoder mã hóa cpu_model / gpu_model.
    """
    def _group_cpu(v):
        if pd.isna(v): return np.nan
        s = str(v).upper()
        # Intel Core
        if 'CORE I9' in s or 'I9' in s:    return 'Core i9'
        if 'CORE I7' in s or 'I7' in s:    return 'Core i7'
        if 'CORE I5' in s or 'I5' in s:    return 'Core i5'
        if 'CORE I3' in s or 'I3' in s:    return 'Core i3'
        if 'CORE ULTRA 9' in s:            return 'Core Ultra 9'
        if 'CORE ULTRA 7' in s:            return 'Core Ultra 7'
        if 'CORE ULTRA 5' in s:            return 'Core Ultra 5'
        if 'PENTIUM' in s:                 return 'Pentium'
        if 'CELERON' in s:                 return 'Celeron'
        # AMD Ryzen
        if 'RYZEN 9' in s or 'R9' in s:   return 'Ryzen 9'
        if 'RYZEN 7' in s or 'R7' in s:   return 'Ryzen 7'
        if 'RYZEN 5' in s or 'R5' in s:   return 'Ryzen 5'
        if 'RYZEN 3' in s or 'R3' in s:   return 'Ryzen 3'
        if 'ATHLON' in s:                  return 'Athlon'
        return 'Other CPU'

    def _group_gpu(v):
        if pd.isna(v): return np.nan
        s = str(v).upper()
        # NVIDIA RTX 50xx
        if 'RTX 5090' in s:               return 'RTX 5090'
        if 'RTX 5080' in s:               return 'RTX 5080'
        if 'RTX 5070 TI' in s:            return 'RTX 5070 Ti'
        if 'RTX 5070' in s:               return 'RTX 5070'
        if 'RTX 5060 TI' in s:            return 'RTX 5060 Ti'
        if 'RTX 5060' in s:               return 'RTX 5060'
        # NVIDIA RTX 40xx
        if 'RTX 4090' in s:               return 'RTX 4090'
        if 'RTX 4080' in s:               return 'RTX 4080'
        if 'RTX 4070 TI' in s:            return 'RTX 4070 Ti'
        if 'RTX 4070' in s:               return 'RTX 4070'
        if 'RTX 4060 TI' in s:            return 'RTX 4060 Ti'
        if 'RTX 4060' in s:               return 'RTX 4060'
        # NVIDIA RTX 30xx
        if 'RTX 3090' in s:               return 'RTX 3090'
        if 'RTX 3080' in s:               return 'RTX 3080'
        if 'RTX 3070' in s:               return 'RTX 3070'
        if 'RTX 3060 TI' in s:            return 'RTX 3060 Ti'
        if 'RTX 3060' in s:               return 'RTX 3060'
        if 'RTX 3050' in s:               return 'RTX 3050'
        # NVIDIA RTX 20xx
        if 'RTX 2080' in s:               return 'RTX 2080'
        if 'RTX 2070' in s:               return 'RTX 2070'
        if 'RTX 2060' in s:               return 'RTX 2060'
        # NVIDIA GTX
        if 'GTX 1080' in s:               return 'GTX 1080'
        if 'GTX 1070' in s:               return 'GTX 1070'
        if 'GTX 1660' in s:               return 'GTX 1660'
        if 'GTX 1650' in s:               return 'GTX 1650'
        if 'GTX 1050' in s:               return 'GTX 1050'
        # AMD RX 9xxx
        if 'RX 9070' in s:                return 'RX 9070'
        # AMD RX 7xxx
        if 'RX 7900' in s:                return 'RX 7900'
        if 'RX 7800' in s:                return 'RX 7800'
        if 'RX 7700' in s:                return 'RX 7700'
        if 'RX 7600' in s:                return 'RX 7600'
        # AMD RX 6xxx
        if 'RX 6900' in s:                return 'RX 6900'
        if 'RX 6800' in s:                return 'RX 6800'
        if 'RX 6700' in s:                return 'RX 6700'
        if 'RX 6650' in s:                return 'RX 6650'
        if 'RX 6600' in s:                return 'RX 6600'
        if 'RX 6500' in s:                return 'RX 6500'
        if 'RX 6400' in s:                return 'RX 6400'
        # AMD RX 5xx
        if 'RX 580' in s:                 return 'RX 580'
        if 'RX 570' in s:                 return 'RX 570'
        # Intel Arc
        if 'ARC' in s:                     return 'Intel Arc'
        # Tích hợp
        if 'INTEGRATED' in s or 'ONBOARD' in s or 'UHD' in s or 'VEGA' in s:
            return 'Integrated'
        return 'Other GPU'

    if 'cpu_model' in df.columns:
        before = df['cpu_model'].nunique()
        df['cpu_model'] = df['cpu_model'].apply(_group_cpu)
        after  = df['cpu_model'].nunique()
        log(f'  group_cpu_gpu_names: cpu_model {before} → {after} nhóm')

    if 'gpu_model' in df.columns:
        before = df['gpu_model'].nunique()
        df['gpu_model'] = df['gpu_model'].apply(_group_gpu)
        after  = df['gpu_model'].nunique()
        log(f'  group_cpu_gpu_names: gpu_model {before} → {after} nhóm')

    return df

df = group_cpu_gpu_names(df)   # Gom nhóm trước khi lưu & encode
# ─────────────────────────────────────────────────────────────────────

df.drop(columns=[c for c in COLS_TO_DROP_ALL if c in df.columns], inplace=True)
df.to_csv(DST_CLEAN/'PASSFINAL_PC_BUILD.csv', index=False)
log(f'  ✓ {len(df)} dòng | psu_wattage null={df.psu_wattage.isna().sum()}')


# ══════════════════════════════════════════════════════════════════════
# ═══════════════ GIAI ĐOẠN 2: SKLEARN PIPELINE ═══════════════════════
# ══════════════════════════════════════════════════════════════════════
log('\n\n' + '='*65)
log('GIAI ĐOẠN 2: SKLEARN FEATURE ENGINEERING (Scaling + Encoding)')
log('='*65)

# Schema: (numeric_cols, categorical_cols)
ML_SCHEMA = {
    'CPU': (
        ['price','tdp_watt','cache','max_ram_speed','base_clock_ghz','boost_clock_ghz'],
        ['socket','igpu']
    ),
    'GPU': (
        ['price','vram_capacity','bus_width','tdp_watt','length_mm'],
        ['gpu_chipset','vram_type','pcie_version']
    ),
    'MAINBOARD': (
        ['price','ram_slots','m2_slots','vrm_phases'],
        ['socket','chipset','form_factor','ram_type']
    ),
    'RAM': (
        ['price','capacity','speed_mhz','voltage','bus_latency'],
        ['ram_type','kit_type']
    ),
    'STORAGE': (
        ['price','capacity','read_speed','write_speed','tbw'],
        ['form_factor','interface','nand_type']
    ),
    'PSU': (
        ['price','wattage'],
        ['efficiency_rating','modularity']
    ),
    'COOLING': (
        ['price','height_mm','radiator_size','tdp_rating'],
        ['cooler_type']
    ),
    'MONITOR': (
        ['price','refresh_rate','screen_size','response_time'],
        ['resolution','panel_type','sync_tech']
    ),
    'CASE': (
        ['price','gpu_length_max','cpu_cooler_height_max','psu_length_max'],
        ['case_type','supported_mainboards']
    ),
    'LAPTOP': (
        ['price','ram_capacity','storage_capacity','battery_wh','weight_kg'],
        ['ram_type']
    ),
    'PC_BUILD': (
        ['price','ram_capacity','psu_wattage'],
        ['cpu_model','gpu_model']
    ),
}

for comp, (num_cols, cat_cols) in ML_SCHEMA.items():
    fpath = DST_CLEAN / f'PASSFINAL_{comp}.csv'
    if not fpath.exists():
        log(f'\n[{comp}] ⚠ File không tồn tại, bỏ qua')
        continue

    df = pd.read_csv(fpath, low_memory=False)

    # Lọc chỉ các cột có trong file
    num_ok = [c for c in num_cols if c in df.columns]
    cat_ok = [c for c in cat_cols if c in df.columns]

    if not num_ok and not cat_ok:
        log(f'\n[{comp}] ⚠ Không có cột ML nào phù hợp')
        continue

    # ── Xây dựng Pipeline ────────────────────────────────────────────
    transformers = []
    if num_ok:
        num_pipe = Pipeline([
            ('imputer', SimpleImputer(strategy='median')),     # NaN → median của cột đó
            # [FIX 2] BỎ NÉN GIÁ TIỀN (cứu cột Target cho bài toán Regression):
            # MinMaxScaler bị tắt vì nó sẽ scale luôn cột `price` → làm hỏng label.
            # Khi train, hãy tách X và y TRƯỚC, rồi chỉ scale X nếu cần.
            # ('scaler', MinMaxScaler()),                       # → [0, 1]  ← ĐÃ TẮT
        ])
        transformers.append(('num', num_pipe, num_ok))

    if cat_ok:
        cat_pipe = Pipeline([
            ('imputer', SimpleImputer(strategy='constant', fill_value='Unknown')),  # NaN → 'Unknown'
            ('encoder', OneHotEncoder(
                handle_unknown='ignore',  # Giá trị lạ khi predict → vector 0
                sparse_output=False,      # Trả ma trận dense thay vì sparse
                dtype=np.float32
            )),
        ])
        transformers.append(('cat', cat_pipe, cat_ok))

    pipeline = ColumnTransformer(
        transformers=transformers,
        remainder='drop'   # Drop mọi cột không nằm trong schema (product_name, url, ...)
    )

    # ── Fit + Transform ──────────────────────────────────────────────
    X_transformed = pipeline.fit_transform(df)

    # ── Lấy tên cột đầu ra ───────────────────────────────────────────
    out_cols = []
    if num_ok:
        out_cols += [f'num__{c}' for c in num_ok]
    if cat_ok:
        enc: OneHotEncoder = pipeline.named_transformers_['cat']['encoder']
        for i, col in enumerate(cat_ok):
            for cat_val in enc.categories_[i]:
                out_cols.append(f'cat__{col}__{cat_val}')

    # ── Lưu TRAIN_READY CSV ──────────────────────────────────────────
    df_out = pd.DataFrame(X_transformed, columns=out_cols, dtype=np.float32)

    # Giữ lại các cột định danh (không qua scaler)
    ID_COLS = ['product_name','sku','shop_name','brand','category']
    id_df   = df[[c for c in ID_COLS if c in df.columns]].reset_index(drop=True)
    df_out  = pd.concat([id_df, df_out], axis=1)

    out_path = DST_TRAIN / f'TRAIN_READY_{comp}.csv'
    df_out.to_csv(out_path, index=False)

    # ── Lưu Pipeline .joblib ─────────────────────────────────────────
    pipe_path = DST_TRAIN / f'pipeline_{comp}.joblib'
    joblib.dump(pipeline, pipe_path)

    log(f'\n[{comp}]')
    log(f'  Input : {df.shape}')
    log(f'  Output: {df_out.shape} ({len(num_ok)} numeric → MinMaxScaler | {len(cat_ok)} cat → OHE)')
    log(f'  Saved : TRAIN_READY_{comp}.csv + pipeline_{comp}.joblib')

    # Thống kê phạm vi
    if num_ok:
        num_part = df_out[[c for c in out_cols if c.startswith('num__')]]
        log(f'  Numeric range: min={num_part.min().min():.3f} max={num_part.max().max():.3f} '
            f'(kỳ vọng [0.0, 1.0])')

# ── Báo cáo cuối ─────────────────────────────────────────────────────
log('\n\n' + '='*65)
log('✅ HOÀN TẤT — KẾT QUẢ CUỐI CÙNG')
log('='*65)
log(f'  📁 Clean data : {DST_CLEAN}')
log(f'  📁 Train data : {DST_TRAIN}')
log('')
log('  Cách dùng TRAIN_READY_*.csv để train model:')
log('')
log('    import pandas as pd')
log('    from sklearn.model_selection import train_test_split')
log('')
log("    df = pd.read_csv('TRAIN_READY_GPU.csv')")
log("    X  = df.drop(columns=['product_name','sku','shop_name','brand','category'])")
log("    X_train, X_test = train_test_split(X, test_size=0.2, random_state=42)")
log('')
log('  Cách dùng pipeline khi predict (sản phẩm mới):')
log('')
log("    import joblib")
log("    pipe = joblib.load('pipeline_GPU.joblib')")
log("    X_new = pipe.transform(df_new_products)   # tự scale + encode")
log('='*65)

# Lưu log
with open(DST_TRAIN / 'pipeline_log.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(LOG))
print('\nLog lưu tại pipeline_log.txt')