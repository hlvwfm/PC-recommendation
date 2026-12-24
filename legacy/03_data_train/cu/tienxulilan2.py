"""
Tiền xử lý toàn bộ dữ liệu PC components — 11 file CSV
Áp dụng tất cả fix theo báo cáo kiểm tra dữ liệu
"""

import pandas as pd
import numpy as np
import re
import os

SRC = r"D:\DACSM\03_data_train\05_FINAL_5_SHOPS_READY"
DST = r"D:\DACSM\03_data_train\05_FINAL_5_SHOPS_READY\cleaned"
os.makedirs(DST, exist_ok=True)

LOG = []
def log(msg): LOG.append(msg); print(msg)

# ─────────────────────────────────────────────
# LOOKUP TABLES
# ─────────────────────────────────────────────

# GPU chipset → TDP (W)  — nguồn: thông số kỹ thuật NVIDIA/AMD chính thức
GPU_TDP = {
    # RTX 50xx
    "RTX 5090": 575, "RTX 5080": 360, "RTX 5070 TI": 300, "RTX 5070": 250,
    # RTX 40xx
    "RTX 4090": 450, "RTX 4080 SUPER": 320, "RTX 4080": 320,
    "RTX 4070 TI SUPER": 285, "RTX 4070 TI": 285, "RTX 4070 SUPER": 220,
    "RTX 4070": 200, "RTX 4060 TI": 165, "RTX 4060": 115,
    # RTX 30xx
    "RTX 3090 TI": 450, "RTX 3090": 350, "RTX 3080 TI": 350, "RTX 3080": 320,
    "RTX 3070 TI": 290, "RTX 3070": 220, "RTX 3060 TI": 200, "RTX 3060": 170,
    "RTX 3050": 130,
    # RTX 20xx
    "RTX 2080 TI": 250, "RTX 2080 SUPER": 250, "RTX 2080": 215,
    "RTX 2070 SUPER": 215, "RTX 2070": 175, "RTX 2060 SUPER": 175, "RTX 2060": 160,
    # GTX 16xx / 10xx
    "GTX 1660 TI": 120, "GTX 1660 SUPER": 125, "GTX 1660": 120,
    "GTX 1650 SUPER": 100, "GTX 1650": 75,
    "GTX 1080 TI": 250, "GTX 1080": 180, "GTX 1070 TI": 180, "GTX 1070": 150,
    "GTX 1060": 120, "GTX 1050 TI": 75, "GTX 1050": 75,
    # AMD RX 7xxx
    "RX 7900 XTX": 355, "RX 7900 XT": 315, "RX 7800 XT": 263,
    "RX 7700 XT": 245, "RX 7600": 165,
    # AMD RX 6xxx
    "RX 6950 XT": 335, "RX 6900 XT": 300, "RX 6800 XT": 300, "RX 6800": 250,
    "RX 6700 XT": 230, "RX 6700": 175, "RX 6650 XT": 180, "RX 6600 XT": 160,
    "RX 6600": 132, "RX 6500 XT": 107, "RX 6400": 53,
    # AMD older
    "RX 580": 185, "RX 570": 150, "RX 560": 80, "RX 550": 50,
}

# GPU chipset → chiều dài card điển hình (mm)
GPU_LENGTH = {
    "RTX 5090": 336, "RTX 5080": 336, "RTX 5070 TI": 305, "RTX 5070": 285,
    "RTX 4090": 336, "RTX 4080 SUPER": 336, "RTX 4080": 336,
    "RTX 4070 TI SUPER": 305, "RTX 4070 TI": 285, "RTX 4070 SUPER": 267,
    "RTX 4070": 244, "RTX 4060 TI": 240, "RTX 4060": 240,
    "RTX 3090 TI": 336, "RTX 3090": 336, "RTX 3080 TI": 320, "RTX 3080": 320,
    "RTX 3070 TI": 290, "RTX 3070": 240, "RTX 3060 TI": 242, "RTX 3060": 242,
    "RTX 3050": 240, "RTX 2080 TI": 267, "RTX 2080": 267, "RTX 2070": 240,
    "RTX 2060": 228, "GTX 1660 TI": 229, "GTX 1660 SUPER": 229,
    "GTX 1660": 229, "GTX 1650": 170, "GTX 1080 TI": 267, "GTX 1080": 267,
    "GTX 1070": 240, "GTX 1060": 228, "GTX 1050 TI": 170, "GTX 1050": 170,
    "RX 7900 XTX": 287, "RX 7900 XT": 287, "RX 7800 XT": 267,
    "RX 6900 XT": 267, "RX 6800 XT": 267, "RX 6800": 267,
    "RX 6700 XT": 267, "RX 6600 XT": 240, "RX 6600": 228, "RX 580": 228,
}

# Chipset keyword → socket (mainboard)
MB_SOCKET = {
    "Z890": "LGA1851", "B860": "LGA1851", "H810": "LGA1851",
    "Z790": "LGA1700", "B760": "LGA1700", "H770": "LGA1700", "H610": "LGA1700",
    "Z690": "LGA1700", "B660": "LGA1700", "H670": "LGA1700",
    "Z590": "LGA1200", "B560": "LGA1200", "H570": "LGA1200", "H510": "LGA1200",
    "Z490": "LGA1200", "B460": "LGA1200", "H470": "LGA1200", "H410": "LGA1200",
    "Z390": "LGA1151", "B365": "LGA1151", "B360": "LGA1151",
    "H370": "LGA1151", "H310": "LGA1151",
    "X299": "LGA2066", "X299M": "LGA2066",
    "C246": "LGA1151", "W480": "LGA1200",
    "X670E": "AM5", "X670": "AM5", "B650E": "AM5", "B650": "AM5",
    "A620": "AM5", "X870E": "AM5", "X870": "AM5",
    "X570": "AM4", "B550": "AM4", "A520": "AM4",
    "X470": "AM4", "B450": "AM4", "A320": "AM4",
    "TRX50": "TR5", "WRX90": "sWRX8", "TRX40": "sTRX4",
}

# ─────────────────────────────────────────────
# HÀM TIỆN ÍCH
# ─────────────────────────────────────────────

def extract_chipset(raw):
    """Tách chipset GPU thuần từ chuỗi variant (ví dụ 'rtx 3070 eagle' → 'RTX 3070')"""
    if pd.isna(raw):
        return np.nan
    s = str(raw).upper().strip()
    # Thứ tự ưu tiên: pattern dài trước
    patterns = [
        r'RTX\s*\d{4}\s*(?:TI\s*SUPER|TI|SUPER)',
        r'RTX\s*\d{4}',
        r'GTX\s*\d{4}\s*(?:TI\s*SUPER|TI|SUPER)',
        r'GTX\s*\d{4}',
        r'RX\s*\d{4}\s*(?:XTX|XT)',
        r'RX\s*\d{4}',
        r'QUADRO\s+\S+',
        r'ARC\s+[A-Z]\d+',
    ]
    for p in patterns:
        m = re.search(p, s)
        if m:
            return re.sub(r'\s+', ' ', m.group().strip())
    return s  # fallback: giữ nguyên uppercase


def gpu_tdp_from_chipset(chipset):
    """Tra TDP theo chipset đã chuẩn hóa"""
    if pd.isna(chipset):
        return np.nan
    c = str(chipset).upper().strip()
    for key, val in GPU_TDP.items():
        if key in c:
            return val
    return np.nan


def gpu_length_from_chipset(chipset):
    for key, val in GPU_LENGTH.items():
        if not pd.isna(chipset) and key in str(chipset).upper():
            return val
    return np.nan


def parse_length_mm(val):
    """Chuyển length_mm về float, trả NaN nếu không hợp lệ (<50 hoặc >500)"""
    try:
        v = float(str(val).replace('mm','').strip())
        if 50 <= v <= 500:
            return v
        return np.nan
    except:
        return np.nan


def socket_from_product(name):
    """Đoán socket từ tên mainboard"""
    if pd.isna(name):
        return np.nan
    s = str(name).upper()
    for chip, sock in MB_SOCKET.items():
        if chip in s:
            return sock
    return np.nan


def normalize_resolution(val):
    """Chuẩn hóa resolution về 'WxH'"""
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    # Tìm WxH pattern (bao gồm × unicode)
    m = re.search(r'(\d{3,4})\s*[x×X]\s*(\d{3,4})', s)
    if m:
        return f"{m.group(1)}x{m.group(2)}"
    # Alias
    aliases = {
        'FHD': '1920x1080', '1080P': '1920x1080',
        'QHD': '2560x1440', '2K': '2560x1440',
        '4K': '3840x2160', 'UHD': '3840x2160',
        '8K': '7680x4320',
    }
    for alias, res in aliases.items():
        if alias in s.upper():
            return res
    return s


def normalize_interface(val):
    """Chuẩn hóa storage interface"""
    if pd.isna(val):
        return np.nan
    s = str(val).upper().strip()
    if re.search(r'GEN\s*5|PCIE\s*5|PCIe\s*5', s):
        return "PCIe Gen 5 NVMe"
    if re.search(r'GEN\s*4|PCIE\s*4|PCIe\s*4', s):
        return "PCIe Gen 4 NVMe"
    if re.search(r'GEN\s*3|PCIE\s*3|PCIe\s*3|NVME|NVMe|M\.2\s*NVMe', s):
        return "PCIe Gen 3 NVMe"
    if re.search(r'SATA', s):
        return "SATA"
    if re.search(r'USB\s*3\.2', s):
        return "USB 3.2"
    if re.search(r'USB\s*3\.0|USB\s*3', s):
        return "USB 3.0"
    if re.search(r'USB', s):
        return "USB"
    return val


def extract_nand(name):
    """Bóc nand_type từ tên sản phẩm"""
    if pd.isna(name):
        return np.nan
    s = str(name).upper()
    for nand in ['QLC', 'TLC', 'MLC', 'SLC']:
        if nand in s:
            return nand
    return np.nan


def normalize_modularity(val):
    if pd.isna(val):
        return np.nan
    s = str(val).upper()
    if 'FULL' in s or 'FULLY' in s:
        return 'Full Modular'
    if 'SEMI' in s:
        return 'Semi Modular'
    if 'NON' in s or 'KHÔNG' in s or 'NONE' in s:
        return 'Non-Modular'
    return np.nan


def normalize_efficiency(val):
    if pd.isna(val):
        return np.nan
    s = str(val).upper()
    for tier in ['TITANIUM', 'PLATINUM', 'GOLD', 'SILVER', 'BRONZE', 'WHITE']:
        if tier in s:
            return f"80 Plus {tier.capitalize()}"
    if '80 PLUS' in s or '80PLUS' in s:
        return '80 Plus'
    return val


def extract_modularity_from_name(name):
    if pd.isna(name):
        return np.nan
    s = str(name).upper()
    if 'FULL MODULAR' in s or 'FULL-MODULAR' in s or 'FULLY MODULAR' in s:
        return 'Full Modular'
    if 'SEMI MODULAR' in s or 'SEMI-MODULAR' in s:
        return 'Semi Modular'
    if 'NON-MODULAR' in s or 'NON MODULAR' in s:
        return 'Non-Modular'
    return np.nan


def extract_efficiency_from_name(name):
    if pd.isna(name):
        return np.nan
    s = str(name).upper()
    for tier in ['TITANIUM', 'PLATINUM', 'GOLD', 'SILVER', 'BRONZE', 'WHITE']:
        if tier in s and ('80 PLUS' in s or '80PLUS' in s or '80+' in s):
            return f"80 Plus {tier.capitalize()}"
    return np.nan


def extract_screen_size(name):
    if pd.isna(name):
        return np.nan
    m = re.search(r'(\d{2}(?:\.\d)?)\s*(?:"|inch|")', str(name), re.IGNORECASE)
    if m:
        return float(m.group(1))
    return np.nan


def extract_response_time(name):
    if pd.isna(name):
        return np.nan
    m = re.search(r'(\d+(?:\.\d+)?)\s*ms', str(name), re.IGNORECASE)
    if m:
        return float(m.group(1))
    return np.nan


# ─────────────────────────────────────────────
# 1. GPU
# ─────────────────────────────────────────────
log("\n═══ GPU ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_GPU.csv")
n0 = len(df)

# Chuẩn hóa gpu_chipset
df['gpu_chipset'] = df['gpu_chipset'].apply(extract_chipset)

# Fix tdp_watt: giá trị PSU wattage (chuỗi "750W" hoặc số không hợp lý > 600)
tdp_numeric = pd.to_numeric(df['tdp_watt'].astype(str).str.replace('W','',regex=False), errors='coerce')
is_psu_val = (
    df['tdp_watt'].astype(str).str.contains('W$', regex=True, na=False) |
    (tdp_numeric > 600)
)
df['tdp_watt_fixed'] = tdp_numeric.where(~is_psu_val, np.nan)
mask_need_tdp = df['tdp_watt_fixed'].isna()
df.loc[mask_need_tdp, 'tdp_watt_fixed'] = df.loc[mask_need_tdp, 'gpu_chipset'].apply(gpu_tdp_from_chipset)
fixed_tdp = is_psu_val.sum()
df['tdp_watt'] = df['tdp_watt_fixed'].astype('Int64')
df.drop(columns=['tdp_watt_fixed'], inplace=True)
log(f"  tdp_watt: sửa {fixed_tdp} dòng sai (PSU wattage) → TDP thực")

# Fix length_mm
df['length_mm_parsed'] = df['length_mm'].apply(parse_length_mm)
mask_bad_len = df['length_mm_parsed'].isna()
df.loc[mask_bad_len, 'length_mm_parsed'] = df.loc[mask_bad_len, 'gpu_chipset'].apply(gpu_length_from_chipset)
fixed_len = mask_bad_len.sum()
df['length_mm'] = df['length_mm_parsed']
df.drop(columns=['length_mm_parsed'], inplace=True)
log(f"  length_mm: sửa {fixed_len} dòng không hợp lệ (<50mm / =0)")

# Dedup
before_dup = len(df)
df = df.drop_duplicates(subset=['product_name','shop_name'])
log(f"  Dedup: xóa {before_dup - len(df)} dòng trùng (còn {len(df)})")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_GPU.csv", index=False)
log(f"  ✓ Lưu CLEANED_GPU.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 2. LAPTOP
# ─────────────────────────────────────────────
log("\n═══ LAPTOP ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_LAPTOP.csv")

# Fix storage_capacity: dùng ssd_gb (giá trị đúng)
df['storage_capacity'] = pd.to_numeric(df['ssd_gb'], errors='coerce')
# Nếu ssd_gb = 0 hoặc NaN, thử bóc từ product_name
mask_no_storage = df['storage_capacity'].isna() | (df['storage_capacity'] == 0)
def extract_storage(name):
    if pd.isna(name): return np.nan
    # TB trước, sau đó GB
    m = re.search(r'(\d+(?:\.\d+)?)\s*TB', str(name), re.IGNORECASE)
    if m: return float(m.group(1)) * 1024
    m = re.search(r'(\d+)\s*GB\s*(?:SSD|HDD|NVMe|M\.2)', str(name), re.IGNORECASE)
    if m: return float(m.group(1))
    return np.nan
df.loc[mask_no_storage, 'storage_capacity'] = df.loc[mask_no_storage, 'product_name'].apply(extract_storage)
log(f"  storage_capacity: fix {mask_no_storage.sum()} dòng (dùng ssd_gb + regex)")

# Fix ram_capacity: dùng ram_gb (giá trị đúng)
df['ram_capacity'] = pd.to_numeric(df['ram_gb'], errors='coerce')
log(f"  ram_capacity: đồng bộ với ram_gb")

# Map cột raw sang cột chuẩn
raw_map = {
    'cpu': 'cpu_detail',
    'vga': 'gpu_detail',
    'loai_ram': 'ram_type',
    'man_hinh': 'display_detail',
}
for src_col, dst_col in raw_map.items():
    if src_col in df.columns:
        mask = df[dst_col].isna() & df[src_col].notna()
        df.loc[mask, dst_col] = df.loc[mask, src_col]
        log(f"  {dst_col}: bổ sung {mask.sum()} dòng từ cột raw '{src_col}'")

# Drop các cột raw và ram_gb, ssd_gb
raw_cols = ['cpu','vga','ssd','ram','loai_ram','man_hinh','tan_so_quet',
            'cong_nghe_man_hinh','can_nang','pin','cong_ket_noi','wifi',
            'nhu_cau','kich_thuoc','ram_gb','ssd_gb']
df.drop(columns=[c for c in raw_cols if c in df.columns], inplace=True)

df.to_csv(f"{DST}/CLEANED_LAPTOP.csv", index=False)
log(f"  ✓ Lưu CLEANED_LAPTOP.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 3. PC_BUILD
# ─────────────────────────────────────────────
log("\n═══ PC_BUILD ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_PC_BUILD.csv")

# Fix ram_capacity: extract từ product_name
df['ram_capacity'] = pd.to_numeric(df['ram_capacity'].astype(str).str.replace('.0','',regex=False), errors='coerce')
mask_zero_ram = df['ram_capacity'].isna() | (df['ram_capacity'] == 0)
def extract_ram_gb(name):
    if pd.isna(name): return np.nan
    m = re.search(r'(\d+)\s*GB(?:\s*RAM|\s*DDR|\s*x|\s)', str(name), re.IGNORECASE)
    if m: return int(m.group(1))
    m = re.search(r'(\d+)GB', str(name), re.IGNORECASE)
    if m and int(m.group(1)) in [4,8,16,32,64,128]: return int(m.group(1))
    return np.nan
df.loc[mask_zero_ram, 'ram_capacity'] = df.loc[mask_zero_ram, 'product_name'].apply(extract_ram_gb)
log(f"  ram_capacity: bóc từ product_name cho {mask_zero_ram.sum()} dòng")

# Fix case_airflow: kính/glass → NaN (đây là loại cửa hông, không phải airflow)
bad_airflow = df['case_airflow'].isin(['kính','glass','Kính','Glass'])
df.loc[bad_airflow, 'case_airflow'] = np.nan
# Giữ mesh và các giá trị hợp lệ
log(f"  case_airflow: xóa {bad_airflow.sum()} giá trị 'kính/glass' → NaN")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_PC_BUILD.csv", index=False)
log(f"  ✓ Lưu CLEANED_PC_BUILD.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 4. MAINBOARD
# ─────────────────────────────────────────────
log("\n═══ MAINBOARD ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_MAINBOARD.csv")

# Fix socket null: đoán từ product_name
mask_null_socket = df['socket'].isna()
df.loc[mask_null_socket, 'socket'] = df.loc[mask_null_socket, 'product_name'].apply(socket_from_product)
still_null = df['socket'].isna().sum()
fixed = mask_null_socket.sum() - still_null
log(f"  socket: vá {fixed}/{mask_null_socket.sum()} dòng null từ product_name (còn {still_null} chưa vá)")

# Fix vrm_phases: 0 → NaN
n_zero_vrm = (df['vrm_phases'] == 0).sum()
df['vrm_phases'] = df['vrm_phases'].replace(0, np.nan)
log(f"  vrm_phases: thay {n_zero_vrm} dòng = 0 → NaN")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_MAINBOARD.csv", index=False)
log(f"  ✓ Lưu CLEANED_MAINBOARD.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 5. MONITOR
# ─────────────────────────────────────────────
log("\n═══ MONITOR ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_MONITOR.csv")

# Chuẩn hóa resolution
df['resolution'] = df['resolution'].apply(normalize_resolution)
log(f"  resolution: chuẩn hóa về format WxH")

# Fix screen_size: 0 → NaN, bóc từ product_name
df['screen_size'] = pd.to_numeric(df['screen_size'], errors='coerce')
mask_zero_ss = df['screen_size'].isna() | (df['screen_size'] == 0)
df.loc[mask_zero_ss, 'screen_size'] = df.loc[mask_zero_ss, 'product_name'].apply(extract_screen_size)
log(f"  screen_size: xử lý {mask_zero_ss.sum()} dòng = 0/null")

# Fix response_time: 0 → NaN, bóc từ product_name
df['response_time'] = pd.to_numeric(df['response_time'], errors='coerce')
mask_zero_rt = df['response_time'].isna() | (df['response_time'] == 0)
df.loc[mask_zero_rt, 'response_time'] = df.loc[mask_zero_rt, 'product_name'].apply(extract_response_time)
log(f"  response_time: xử lý {mask_zero_rt.sum()} dòng = 0/null")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_MONITOR.csv", index=False)
log(f"  ✓ Lưu CLEANED_MONITOR.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 6. STORAGE
# ─────────────────────────────────────────────
log("\n═══ STORAGE ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_STORAGE.csv")

# Chuẩn hóa interface
n_null_iface = df['interface'].isna().sum()
df['interface'] = df['interface'].apply(normalize_interface)
# Nếu còn null, bóc từ product_name
def interface_from_name(name):
    if pd.isna(name): return np.nan
    s = str(name).upper()
    if 'GEN 5' in s or 'GEN5' in s: return 'PCIe Gen 5 NVMe'
    if 'GEN 4' in s or 'GEN4' in s: return 'PCIe Gen 4 NVMe'
    if 'NVME' in s or 'NVMe' in s: return 'PCIe Gen 3 NVMe'
    if 'M.2' in s: return 'PCIe Gen 3 NVMe'
    if 'SATA' in s: return 'SATA'
    if 'HDD' in s: return 'SATA'
    if 'SSD' in s and 'M.2' not in s: return 'SATA'
    return np.nan
still_null_iface = df['interface'].isna()
df.loc[still_null_iface, 'interface'] = df.loc[still_null_iface, 'product_name'].apply(interface_from_name)
log(f"  interface: chuẩn hóa + vá {n_null_iface} null từ product_name")

# Bóc nand_type
n_null_nand = df['nand_type'].isna().sum()
mask_null_nand = df['nand_type'].isna()
df.loc[mask_null_nand, 'nand_type'] = df.loc[mask_null_nand, 'product_name'].apply(extract_nand)
fixed_nand = n_null_nand - df['nand_type'].isna().sum()
log(f"  nand_type: bóc được {fixed_nand}/{n_null_nand} dòng null từ product_name")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_STORAGE.csv", index=False)
log(f"  ✓ Lưu CLEANED_STORAGE.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 7. PSU
# ─────────────────────────────────────────────
log("\n═══ PSU ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_PSU.csv")

# Chuẩn hóa modularity
n_null_mod = df['modularity'].isna().sum()
df['modularity'] = df['modularity'].apply(normalize_modularity)
# Bóc thêm từ product_name nếu còn null
mask_null_mod = df['modularity'].isna()
df.loc[mask_null_mod, 'modularity'] = df.loc[mask_null_mod, 'product_name'].apply(extract_modularity_from_name)
fixed_mod = n_null_mod - df['modularity'].isna().sum()
log(f"  modularity: chuẩn hóa format + vá {fixed_mod}/{n_null_mod} null từ product_name")

# Chuẩn hóa efficiency_rating
n_null_eff = df['efficiency_rating'].isna().sum()
df['efficiency_rating'] = df['efficiency_rating'].apply(normalize_efficiency)
mask_null_eff = df['efficiency_rating'].isna()
df.loc[mask_null_eff, 'efficiency_rating'] = df.loc[mask_null_eff, 'product_name'].apply(extract_efficiency_from_name)
fixed_eff = n_null_eff - df['efficiency_rating'].isna().sum()
log(f"  efficiency_rating: chuẩn hóa format + vá {fixed_eff}/{n_null_eff} null từ product_name")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_PSU.csv", index=False)
log(f"  ✓ Lưu CLEANED_PSU.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 8. COOLING
# ─────────────────────────────────────────────
log("\n═══ COOLING ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_COOLING.csv")

# Dọn socket_support: strip \xa0, \n, khoảng trắng thừa
def clean_socket_str(val):
    if pd.isna(val): return np.nan
    s = str(val)
    s = s.replace('\xa0', ' ').replace('\n', ' | ').replace('\r', '')
    s = re.sub(r'\s+', ' ', s).strip()
    return s if s else np.nan

n_dirty = df['socket_support'].notna().sum()
df['socket_support'] = df['socket_support'].apply(clean_socket_str)
log(f"  socket_support: dọn ký tự \\xa0 và xuống dòng cho {n_dirty} dòng")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_COOLING.csv", index=False)
log(f"  ✓ Lưu CLEANED_COOLING.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 9. CASE
# ─────────────────────────────────────────────
log("\n═══ CASE ═══")
df = pd.read_csv(f"{SRC}/FINAL_5SHOPS_CASE.csv")

# Fix airflow_design: kính/glass → NaN
bad_vals = df['airflow_design'].isin(['kính','glass','Kính','Glass'])
df.loc[bad_vals, 'airflow_design'] = np.nan
log(f"  airflow_design: xóa {bad_vals.sum()} giá trị 'kính/glass' → NaN")

# Drop ram_gb, ssd_gb
df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)

df.to_csv(f"{DST}/CLEANED_CASE.csv", index=False)
log(f"  ✓ Lưu CLEANED_CASE.csv — {len(df)} dòng")


# ─────────────────────────────────────────────
# 10. CPU & RAM — chủ yếu drop cột thừa
# ─────────────────────────────────────────────
for fname, label in [('FINAL_5SHOPS_CPU.csv','CPU'), ('FINAL_5SHOPS_RAM.csv','RAM')]:
    log(f"\n═══ {label} ═══")
    df = pd.read_csv(f"{SRC}/{fname}")
    df.drop(columns=['ram_gb','ssd_gb'], errors='ignore', inplace=True)
    out = f"{DST}/CLEANED_{label}.csv"
    df.to_csv(out, index=False)
    log(f"  ✓ Lưu CLEANED_{label}.csv — {len(df)} dòng (drop ram_gb/ssd_gb)")


# ─────────────────────────────────────────────
# BÁO CÁO TỔNG HỢP
# ─────────────────────────────────────────────
log("\n\n" + "="*55)
log("HOÀN TẤT TIỀN XỬ LÝ")
log("="*55)
log(f"File đầu ra: {DST}/")
for f in sorted(os.listdir(DST)):
    df_out = pd.read_csv(f"{DST}/{f}")
    null_pct = (df_out.isna().sum().sum() / (df_out.shape[0]*df_out.shape[1]) * 100)
    log(f"  {f:<30} {df_out.shape[0]:>5} dòng × {df_out.shape[1]:>2} cột  |  null: {null_pct:.1f}%")

# Ghi log ra file
with open(f"{DST}/preprocessing_log.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(LOG))
print("\nLog đã lưu vào preprocessing_log.txt")