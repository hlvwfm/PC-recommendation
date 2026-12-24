"""
Tiền xử lý PASS 2 — Sửa các lỗi còn sót sau pass 1
Input : CLEANED_*.csv (từ pass 1)
Output: FINAL_*.csv   (sạch, sẵn sàng chuẩn hóa)
"""

import pandas as pd
import numpy as np
import re, os

SRC = r"D:\DACSM\03_data_train\05_FINAL_5_SHOPS_READY\cleaned"
DST = r"D:\DACSM\03_data_train\05_FINAL_5_SHOPS_READY\final"
os.makedirs(DST, exist_ok=True)

LOG = []
def log(msg): LOG.append(msg); print(msg)

# ─────────────────────────────────────────────
# LOOKUP TABLES MỞ RỘNG
# ─────────────────────────────────────────────

GPU_TDP = {
    "RTX 5090": 575, "RTX 5080": 360, "RTX 5070 TI": 300, "RTX 5070": 250,
    "RTX 5060 TI": 180, "RTX 5060": 150, "RTX 5050": 120,
    "RTX 4090": 450, "RTX 4080 SUPER": 320, "RTX 4080": 320,
    "RTX 4070 TI SUPER": 285, "RTX 4070 TI": 285, "RTX 4070 SUPER": 220,
    "RTX 4070": 200, "RTX 4060 TI": 165, "RTX 4060": 115,
    "RTX 3090 TI": 450, "RTX 3090": 350, "RTX 3080 TI": 350, "RTX 3080": 320,
    "RTX 3070 TI": 290, "RTX 3070": 220, "RTX 3060 TI": 200, "RTX 3060": 170,
    "RTX 3050": 130,
    "RTX 2080 TI": 250, "RTX 2080 SUPER": 250, "RTX 2080": 215,
    "RTX 2070 SUPER": 215, "RTX 2070": 175, "RTX 2060 SUPER": 175, "RTX 2060": 160,
    "GTX 1660 TI": 120, "GTX 1660 SUPER": 125, "GTX 1660": 120,
    "GTX 1650 SUPER": 100, "GTX 1650": 75,
    "GTX 1080 TI": 250, "GTX 1080": 180, "GTX 1070 TI": 180, "GTX 1070": 150,
    "GTX 1060": 120, "GTX 1050 TI": 75, "GTX 1050": 75,
    "GT 1030": 30, "GT 730": 25, "GT 710": 19,
    "RX 7900 XTX": 355, "RX 7900 XT": 315, "RX 7800 XT": 263,
    "RX 7700 XT": 245, "RX 7600": 165,
    "RX 6950 XT": 335, "RX 6900 XT": 300, "RX 6800 XT": 300, "RX 6800": 250,
    "RX 6700 XT": 230, "RX 6700": 175, "RX 6650 XT": 180,
    "RX 6600 XT": 160, "RX 6600": 132, "RX 6500 XT": 107, "RX 6400": 53,
    "RX 580": 185, "RX 570": 150, "RX 560": 80, "RX 550": 50,
    "QUADRO RTX 8000": 260, "QUADRO RTX 6000": 260, "QUADRO RTX 4000": 160,
    "RADEON PRO WX9100": 230,
}

GPU_LENGTH = {
    "RTX 5090": 336, "RTX 5080": 336, "RTX 5070 TI": 305, "RTX 5070": 285,
    "RTX 5060": 240, "RTX 5050": 200,
    "RTX 4090": 336, "RTX 4080": 336, "RTX 4070 TI": 285, "RTX 4070": 244,
    "RTX 4060 TI": 240, "RTX 4060": 240,
    "RTX 3090": 336, "RTX 3080": 320, "RTX 3070": 240,
    "RTX 3060 TI": 242, "RTX 3060": 242, "RTX 3050": 240,
    "RTX 2080 TI": 267, "RTX 2080": 267, "RTX 2070": 240, "RTX 2060": 228,
    "GTX 1660": 229, "GTX 1650": 170, "GTX 1080 TI": 267,
    "GTX 1080": 267, "GTX 1070": 240, "GTX 1060": 228,
    "GTX 1050 TI": 170, "GTX 1050": 170, "GT 1030": 145, "GT 730": 145,
    "RX 7900 XTX": 287, "RX 7900 XT": 287, "RX 7800 XT": 267,
    "RX 6900 XT": 267, "RX 6800 XT": 267, "RX 6800": 267,
    "RX 6700 XT": 267, "RX 6600 XT": 240, "RX 6600": 228, "RX 580": 228,
}

CPU_SOCKET_MAP = {
    "ARROW LAKE": "LGA1851", "CORE ULTRA 200": "LGA1851",
    "RAPTOR LAKE": "LGA1700", "ALDER LAKE": "LGA1700",
    "CORE ULTRA 100": "LGA1851",
    "ROCKET LAKE": "LGA1200", "COMET LAKE": "LGA1200",
    "CORE I9-14": "LGA1700", "CORE I7-14": "LGA1700", "CORE I5-14": "LGA1700",
    "CORE I9-13": "LGA1700", "CORE I7-13": "LGA1700", "CORE I5-13": "LGA1700", "CORE I3-13": "LGA1700",
    "CORE I9-12": "LGA1700", "CORE I7-12": "LGA1700", "CORE I5-12": "LGA1700", "CORE I3-12": "LGA1700",
    "CORE I9-11": "LGA1200", "CORE I7-11": "LGA1200", "CORE I5-11": "LGA1200",
    "CORE I9-10": "LGA1200", "CORE I7-10": "LGA1200", "CORE I5-10": "LGA1200",
    "XEON PLATINUM": "LGA3647", "XEON GOLD": "LGA3647", "XEON SILVER": "LGA3647",
    "XEON E5": "LGA2011", "XEON E3-1": "LGA1151",
    "THREADRIPPER PRO 7": "sWRX9", "THREADRIPPER PRO 5": "sWRX8", "THREADRIPPER PRO 3": "sWRX8",
    "THREADRIPPER 3": "sTRX4",
    "RYZEN 9 9": "AM5", "RYZEN 7 9": "AM5", "RYZEN 5 9": "AM5",
    "RYZEN 9 7": "AM5", "RYZEN 7 7": "AM5", "RYZEN 5 7": "AM5", "RYZEN 3 7": "AM5",
    "RYZEN AI 9": "AM5", "RYZEN AI 7": "AM5",
    "RYZEN 9 5": "AM4", "RYZEN 7 5": "AM4", "RYZEN 5 5": "AM4", "RYZEN 3 5": "AM4",
    "RYZEN 9 3": "AM4", "RYZEN 7 3": "AM4", "RYZEN 5 3": "AM4", "RYZEN 3 3": "AM4",
    "ATHLON": "AM4",
}

MB_CHIPSET_MAP = {
    "Z890": "Z890", "B860": "B860", "H810": "H810",
    "Z790": "Z790", "B760": "B760", "H770": "H770", "H610": "H610",
    "Z690": "Z690", "B660": "B660", "H670": "H670",
    "Z590": "Z590", "B560": "B560", "H570": "H570", "H510": "H510",
    "Z490": "Z490", "B460": "B460", "H470": "H470", "H410": "H410",
    "Z390": "Z390", "B365": "B365", "B360": "B360", "H370": "H370", "H310": "H310",
    "X870": "X870", "X670": "X670", "B650": "B650", "A620": "A620",
    "X570": "X570", "B550": "B550", "A520": "A520",
    "X470": "X470", "B450": "B450", "A320": "A320",
    "TRX50": "TRX50", "TRX40": "TRX40", "WRX90": "WRX90",
    "X299": "X299", "C246": "C246", "W480": "W480",
    "X79": "X79", "X99": "X99",
}

# ─────────────────────────────────────────────
# HÀM TIỆN ÍCH
# ─────────────────────────────────────────────

def extract_chipset_from_name(name):
    """Bóc chipset GPU từ product_name"""
    if pd.isna(name): return np.nan
    s = str(name).upper()
    patterns = [
        r'RTX\s*\d{4}\s*(?:TI\s*SUPER|TI|SUPER)',
        r'RTX\s*\d{4}',
        r'GTX\s*\d{4}\s*(?:TI\s*SUPER|TI|SUPER)',
        r'GTX\s*\d{4}',
        r'GT\s*\d{4}', r'GT\s*\d{3}',
        r'RX\s*\d{4}\s*(?:XTX|XT)',
        r'RX\s*\d{4}',
        r'RADEON\s+PRO\s+\S+',
        r'QUADRO\s+RTX\s*\d{4}',
        r'ARC\s+[A-Z]\d+',
    ]
    for p in patterns:
        m = re.search(p, s)
        if m:
            return re.sub(r'\s+', ' ', m.group().strip())
    return np.nan


def gpu_tdp(chipset):
    if pd.isna(chipset): return np.nan
    c = str(chipset).upper()
    for k, v in GPU_TDP.items():
        if k in c: return v
    return np.nan


def gpu_len(chipset):
    if pd.isna(chipset): return np.nan
    c = str(chipset).upper()
    for k, v in GPU_LENGTH.items():
        if k in c: return v
    return np.nan


def cpu_socket(name):
    if pd.isna(name): return np.nan
    s = str(name).upper()
    for k, v in CPU_SOCKET_MAP.items():
        if k in s: return v
    return np.nan


def mb_chipset(name):
    if pd.isna(name): return np.nan
    s = str(name).upper()
    for k, v in MB_CHIPSET_MAP.items():
        if re.search(r'\b' + k + r'\b', s):
            return v
    return np.nan


def normalize_form_factor(val):
    if pd.isna(val): return np.nan
    s = str(val).upper().strip().replace('\xa0', ' ').split()[0]
    if 'EATX' in s or 'E-ATX' in s or 'EXTENDED' in s: return 'E-ATX'
    if 'ATX' in s and 'MICRO' not in s and 'MINI' not in s and 'MATX' not in s: return 'ATX'
    if 'MATX' in s or 'MICRO' in s: return 'Micro-ATX'
    if 'ITX' in s: return 'Mini-ITX'
    return val.strip()


def normalize_case_type(val):
    if pd.isna(val): return np.nan
    s = str(val).strip().lower()
    if 'full' in s: return 'Full Tower'
    if 'mid' in s: return 'Mid Tower'
    if 'mini' in s: return 'Mini Tower'
    if 'micro' in s: return 'Micro Tower'
    if 'slim' in s or 'htpc' in s: return 'Slim'
    return val.strip().title()


def normalize_ram_type(val):
    if pd.isna(val): return np.nan
    s = str(val).upper()
    for t in ['DDR5', 'DDR4', 'DDR3', 'LPDDR5X', 'LPDDR5', 'LPDDR4X', 'LPDDR4']:
        if t in s: return t
    return np.nan


def normalize_storage_form(val):
    if pd.isna(val): return np.nan
    s = str(val).upper().strip()
    if '2280' in s or 'M.2' in s or 'M2' in s: return 'M.2 2280'
    if '2242' in s: return 'M.2 2242'
    if '3.5' in s: return '3.5"'
    if '2.5' in s: return '2.5"'
    return val.strip()


def normalize_panel_type(val):
    if pd.isna(val): return np.nan
    s = str(val).upper()
    if 'OLED' in s or 'QD-OLED' in s or 'WOLED' in s: return 'OLED'
    if 'FAST IPS' in s or 'IPS' in s: return 'IPS'
    if 'VA' in s: return 'VA'
    if 'TN' in s: return 'TN'
    return val.strip()


def normalize_psu_form(val):
    if pd.isna(val): return np.nan
    s = str(val).upper()
    if 'SFX' in s: return 'SFX'
    if 'TFX' in s: return 'TFX'
    if 'ATX' in s: return 'ATX'
    return val.strip()


def extract_ram_gb(name):
    if pd.isna(name): return np.nan
    s = str(name)
    m = re.search(r'(?:ram|ram\s+)(\d+)\s*GB', s, re.IGNORECASE)
    if m and int(m.group(1)) in [2,4,6,8,12,16,24,32,48,64,96,128,192,256,384,512]:
        return int(m.group(1))
    m = re.search(r'(\d+)GB\s*(?:\(|\+|x\d|DDR)', s, re.IGNORECASE)
    if m and int(m.group(1)) in [2,4,6,8,12,16,24,32,48,64,96,128,192,256,384,512]:
        return int(m.group(1))
    return np.nan


def extract_storage_gb(name):
    if pd.isna(name): return np.nan
    s = str(name)
    m = re.search(r'(\d+(?:\.\d+)?)\s*TB', s, re.IGNORECASE)
    if m: return float(m.group(1)) * 1024
    m = re.search(r'(\d+)\s*GB\s*(?:SSD|HDD|NVMe|M\.2|SATA|PCIe)', s, re.IGNORECASE)
    if m: return float(m.group(1))
    m = re.search(r'SSD[^\d]*(\d+)\s*GB', s, re.IGNORECASE)
    if m: return float(m.group(1))
    return np.nan


def extract_ram_speed(name):
    if pd.isna(name): return np.nan
    m = re.search(r'(\d{3,5})\s*(?:MHz|Mhz|MHZ|mhz)', str(name))
    if m: return int(m.group(1))
    return np.nan


def extract_storage_cap(name):
    """Bóc dung lượng storage từ product_name"""
    if pd.isna(name): return np.nan
    s = str(name)
    m = re.search(r'(\d+(?:\.\d+)?)\s*TB', s, re.IGNORECASE)
    if m: return float(m.group(1)) * 1024
    patterns = [
        r'(\d+)\s*GB',
        r'(\d+(?:\.\d+)?)\s*Gb',
    ]
    for p in patterns:
        m = re.search(p, s, re.IGNORECASE)
        if m:
            v = float(m.group(1))
            if v >= 120: return v
    return np.nan


def extract_wattage(name):
    if pd.isna(name): return np.nan
    m = re.search(r'(\d{3,4})\s*W(?:\b|att)', str(name), re.IGNORECASE)
    if m: return int(m.group(1))
    return np.nan


def extract_refresh_rate(name):
    if pd.isna(name): return np.nan
    m = re.search(r'(\d+)\s*Hz', str(name), re.IGNORECASE)
    if m: return int(m.group(1))
    return np.nan


def extract_screen_size(name):
    if pd.isna(name): return np.nan
    m = re.search(r'(\d{2}(?:\.\d+)?)\s*(?:"|inch|")', str(name), re.IGNORECASE)
    if m: return float(m.group(1))
    return np.nan


# ─────────────────────────────────────────────
# 1. GPU — vá chipset, tdp, length còn null
# ─────────────────────────────────────────────
log("\n═══ GPU (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_GPU.csv")

# Lọc bỏ dòng không phải GPU (ví dụ RAM lọt vào file GPU)
not_gpu = df['product_name'].str.contains(
    r'^(?:RAM|Laptop|Màn hình|Ổ cứng|Nguồn|Case|CPU|Mainboard)',
    case=False, na=False
) & df['gpu_chipset'].isna()
df = df[~not_gpu].copy()
log(f"  Xóa {not_gpu.sum()} dòng không phải GPU (RAM/Laptop/... lọt file)")

# Bóc chipset từ product_name nếu còn null
mask = df['gpu_chipset'].isna()
df.loc[mask, 'gpu_chipset'] = df.loc[mask, 'product_name'].apply(extract_chipset_from_name)
log(f"  gpu_chipset: vá {mask.sum()} null từ product_name → còn {df['gpu_chipset'].isna().sum()}")

# Vá tdp_watt còn null
mask = df['tdp_watt'].isna()
df.loc[mask, 'tdp_watt'] = df.loc[mask, 'gpu_chipset'].apply(gpu_tdp)
log(f"  tdp_watt: vá {mask.sum()} null → còn {df['tdp_watt'].isna().sum()}")

# Vá length_mm còn null
mask = df['length_mm'].isna()
df.loc[mask, 'length_mm'] = df.loc[mask, 'gpu_chipset'].apply(gpu_len)
log(f"  length_mm: vá {mask.sum()} null → còn {df['length_mm'].isna().sum()}")

df.to_csv(f"{DST}/FINAL_GPU.csv", index=False)
log(f"  ✓ FINAL_GPU.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 2. LAPTOP — vá ram_capacity + storage_capacity
# ─────────────────────────────────────────────
log("\n═══ LAPTOP (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_LAPTOP.csv")

mask_ram = df['ram_capacity'].isna() | (df['ram_capacity'] == 0)
df.loc[mask_ram, 'ram_capacity'] = df.loc[mask_ram, 'product_name'].apply(extract_ram_gb)
log(f"  ram_capacity: vá {mask_ram.sum()} null/0 → còn {df['ram_capacity'].isna().sum()}")

mask_stor = df['storage_capacity'].isna() | (df['storage_capacity'] == 0)
df.loc[mask_stor, 'storage_capacity'] = df.loc[mask_stor, 'product_name'].apply(extract_storage_gb)
log(f"  storage_capacity: vá {mask_stor.sum()} null/0 → còn {df['storage_capacity'].isna().sum()}")

# Chuẩn hóa ram_type
df['ram_type'] = df['ram_type'].apply(normalize_ram_type)

df.to_csv(f"{DST}/FINAL_LAPTOP.csv", index=False)
log(f"  ✓ FINAL_LAPTOP.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 3. MAINBOARD — vá chipset, chuẩn form_factor
# ─────────────────────────────────────────────
log("\n═══ MAINBOARD (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_MAINBOARD.csv")

mask = df['chipset'].isna()
df.loc[mask, 'chipset'] = df.loc[mask, 'product_name'].apply(mb_chipset)
log(f"  chipset: vá {mask.sum()} null → còn {df['chipset'].isna().sum()}")

# Chuẩn hóa form_factor
df['form_factor'] = df['form_factor'].apply(normalize_form_factor)
log(f"  form_factor: chuẩn hóa (ATX/Micro-ATX/Mini-ITX/E-ATX)")

# Chuẩn hóa ram_type
df['ram_type'] = df['ram_type'].apply(normalize_ram_type)

df.to_csv(f"{DST}/FINAL_MAINBOARD.csv", index=False)
log(f"  ✓ FINAL_MAINBOARD.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 4. CPU — vá socket + base_boost_clock
# ─────────────────────────────────────────────
log("\n═══ CPU (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_CPU.csv")

mask = df['socket'].isna()
df.loc[mask, 'socket'] = df.loc[mask, 'product_name'].apply(cpu_socket)
log(f"  socket: vá {mask.sum()} null → còn {df['socket'].isna().sum()}")

# base_boost_clock: bóc từ product_name dạng "3.6 GHz / 4.8 GHz" hoặc "(Up 5.5GHz)"
def extract_clock(name):
    if pd.isna(name): return np.nan
    m = re.search(r'(\d+\.\d+)\s*GHz', str(name), re.IGNORECASE)
    if m: return m.group(0).strip()
    return np.nan

mask = df['base_boost_clock'].isna()
df.loc[mask, 'base_boost_clock'] = df.loc[mask, 'product_name'].apply(extract_clock)
log(f"  base_boost_clock: vá {mask.sum()} null → còn {df['base_boost_clock'].isna().sum()}")

df.to_csv(f"{DST}/FINAL_CPU.csv", index=False)
log(f"  ✓ FINAL_CPU.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 5. RAM — vá capacity, speed, chuẩn ram_type
# ─────────────────────────────────────────────
log("\n═══ RAM (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_RAM.csv")

# Chuẩn hóa ram_type trước
df['ram_type'] = df['ram_type'].apply(normalize_ram_type)
log(f"  ram_type: chuẩn hóa (DDR4/DDR5/...) → còn {df['ram_type'].isna().sum()} null")

# Vá capacity từ product_name
mask = df['capacity'].isna()
df.loc[mask, 'capacity'] = df.loc[mask, 'product_name'].apply(
    lambda n: re.search(r'(\d+)GB', str(n), re.IGNORECASE) and
              int(re.search(r'(\d+)GB', str(n), re.IGNORECASE).group(1))
              if re.search(r'(\d+)GB', str(n), re.IGNORECASE) else np.nan
)
log(f"  capacity: vá {mask.sum()} null → còn {df['capacity'].isna().sum()}")

# Vá speed_mhz
mask = df['speed_mhz'].isna()
df.loc[mask, 'speed_mhz'] = df.loc[mask, 'product_name'].apply(extract_ram_speed)
log(f"  speed_mhz: vá {mask.sum()} null → còn {df['speed_mhz'].isna().sum()}")

df.to_csv(f"{DST}/FINAL_RAM.csv", index=False)
log(f"  ✓ FINAL_RAM.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 6. STORAGE — vá capacity, chuẩn form_factor
# ─────────────────────────────────────────────
log("\n═══ STORAGE (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_STORAGE.csv")

mask = df['capacity'].isna()
df.loc[mask, 'capacity'] = df.loc[mask, 'product_name'].apply(extract_storage_cap)
log(f"  capacity: vá {mask.sum()} null → còn {df['capacity'].isna().sum()}")

df['form_factor'] = df['form_factor'].apply(normalize_storage_form)
log(f"  form_factor: chuẩn hóa (M.2 2280 / 2.5\" / 3.5\")")

df.to_csv(f"{DST}/FINAL_STORAGE.csv", index=False)
log(f"  ✓ FINAL_STORAGE.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 7. MONITOR — vá refresh_rate, screen_size, chuẩn panel_type
# ─────────────────────────────────────────────
log("\n═══ MONITOR (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_MONITOR.csv")

mask = df['refresh_rate'].isna()
df.loc[mask, 'refresh_rate'] = df.loc[mask, 'product_name'].apply(extract_refresh_rate)
log(f"  refresh_rate: vá {mask.sum()} null → còn {df['refresh_rate'].isna().sum()}")

mask = df['screen_size'].isna() | (df['screen_size'] == 0)
df.loc[mask, 'screen_size'] = df.loc[mask, 'product_name'].apply(extract_screen_size)
log(f"  screen_size: vá {mask.sum()} null → còn {df['screen_size'].isna().sum()}")

df['panel_type'] = df['panel_type'].apply(normalize_panel_type)
log(f"  panel_type: chuẩn hóa (IPS/VA/TN/OLED)")

df.to_csv(f"{DST}/FINAL_MONITOR.csv", index=False)
log(f"  ✓ FINAL_MONITOR.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 8. PSU — vá wattage, chuẩn form_factor
# ─────────────────────────────────────────────
log("\n═══ PSU (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_PSU.csv")

mask = df['wattage'].isna()
df.loc[mask, 'wattage'] = df.loc[mask, 'product_name'].apply(extract_wattage)
log(f"  wattage: vá {mask.sum()} null → còn {df['wattage'].isna().sum()}")

df['form_factor'] = df['form_factor'].apply(normalize_psu_form)
log(f"  form_factor: chuẩn hóa (ATX/SFX/TFX)")

df.to_csv(f"{DST}/FINAL_PSU.csv", index=False)
log(f"  ✓ FINAL_PSU.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 9. CASE — chuẩn case_type, form_factor
# ─────────────────────────────────────────────
log("\n═══ CASE (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_CASE.csv")

df['case_type'] = df['case_type'].apply(normalize_case_type)
log(f"  case_type: chuẩn hóa (Mid/Full/Mini/Micro Tower)")

df['supported_mainboards'] = df['supported_mainboards'].str.replace('\xa0', ' ', regex=False).str.strip()

df.to_csv(f"{DST}/FINAL_CASE.csv", index=False)
log(f"  ✓ FINAL_CASE.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 10. PC_BUILD — vá ram_capacity tốt hơn
# ─────────────────────────────────────────────
log("\n═══ PC_BUILD (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_PC_BUILD.csv")

mask = df['ram_capacity'].isna() | (df['ram_capacity'] == 0)
df.loc[mask, 'ram_capacity'] = df.loc[mask, 'product_name'].apply(extract_ram_gb)
log(f"  ram_capacity: vá thêm {mask.sum()} null → còn {df['ram_capacity'].isna().sum()}")

df.to_csv(f"{DST}/FINAL_PC_BUILD.csv", index=False)
log(f"  ✓ FINAL_PC_BUILD.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 11. COOLING — copy qua
# ─────────────────────────────────────────────
log("\n═══ COOLING (pass 2) ═══")
df = pd.read_csv(f"{SRC}/CLEANED_COOLING.csv")
df.to_csv(f"{DST}/FINAL_COOLING.csv", index=False)
log(f"  ✓ FINAL_COOLING.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# BÁO CÁO TỔNG HỢP
# ─────────────────────────────────────────────
log("\n\n" + "="*60)
log("HOÀN TẤT PASS 2")
log("="*60)
for f in sorted(os.listdir(DST)):
    if not f.endswith('.csv'): continue
    d = pd.read_csv(f"{DST}/{f}")
    null_pct = d.isna().sum().sum() / (d.shape[0]*d.shape[1]) * 100
    log(f"  {f:<32} {d.shape[0]:>5} dòng × {d.shape[1]:>2} cột  |  null: {null_pct:.1f}%")

with open(f"{DST}/pass2_log.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(LOG))
print("\nLog lưu tại pass2_log.txt")