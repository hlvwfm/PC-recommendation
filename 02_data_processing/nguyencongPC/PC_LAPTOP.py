import re
import argparse
import pandas as pd
import os

# ═══════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════

def _seg(spec_str: str, *keys) -> str | None:
    if not isinstance(spec_str, str):
        return None
    for key in keys:
        pattern = rf'(?:^|[|])\s*{re.escape(key)}\s*[:/]\s*([^|]+)'
        m = re.search(pattern, spec_str, re.I)
        if m:
            return m.group(1).strip()
    return None

# ═══════════════════════════════════════════════════════════════════════════
# EXTRACTORS
# ═══════════════════════════════════════════════════════════════════════════

BRAND_MAP = {
    'hp': 'HP', 'lenovo': 'Lenovo', 'dell': 'Dell', 
    'asus': 'ASUS', 'acer': 'Acer', 'msi': 'MSI', 'gigabyte': 'Gigabyte',
}

def extract_brand(name: str) -> str:
    n = name.lower()
    for kw, brand in BRAND_MAP.items():
        if re.search(r'\b' + kw + r'\b', n):
            return brand
    if re.search(r'\bncpc\b', n, re.I): return 'NCPC'
    if re.search(r'\bbts\b', n, re.I): return 'BTS'
    if re.match(r'^bộ\s+pc|^bo\s+pc', n): return 'NCPC'
    return 'Unknown'

def extract_cpu(name: str, core: str, all_specs: str) -> str:
    for src in [core, all_specs]:
        cpu = _seg(src, 'cpu', 'bộ vi xử lý', 'bo vi xu ly', 'processor')
        if cpu: return cpu.strip()[:150]
    m = re.search(r'((?:intel\s+)?core\s+(?:ultra\s+)?[i\d][3579][\w\-\s]+?(?=,|\||\(|\[|ram|ssd|vga|$)|ryzen\s+\d[\w\s\d]+?(?=,|\||\(|\[|ram|ssd|$)|xeon[\s\w]+?(?=,|\||\(|\[|$)|core ultra \d+[\s\w]*?(?=,|\||\(|\[|$))', name, re.I)
    return m.group(1).strip() if m else ''

def extract_gpu(name: str, core: str, all_specs: str) -> str:
    for src in [core, all_specs]:
        gpu = _seg(src, 'vga', 'card đồ họa', 'card do hoa', 'đồ họa', 'do hoa', 'gpu', 'vga onboard')
        if gpu and not re.search(r'intel\s+(uhd|hd|iris)|intel graphics', gpu, re.I):
            return gpu.strip()[:150]
    m = re.search(r'(rtx\s*\d{4}[\w\s]*?(?=,|\||\(|\[|$)|gtx\s*\d{4}[\w\s]*?(?=,|\||\(|\[|$)|rx\s*\d{4}[\w\s]*?(?=,|\||\(|\[|$)|radeon[\s\w]+?(?=,|\||\(|\[|$))', name, re.I)
    return m.group(1).strip() if m else ''

def extract_ram(name: str, core: str, all_specs: str) -> str:
    for src in [core, all_specs]:
        ram = _seg(src, 'ram', 'bộ nhớ trong', 'bo nho')
        if ram: return ram.strip()[:100]
    m = re.search(r'([\d]+\s*[xX×]?\s*[\d]*\s*GB(?:\s*DDR\d(?:\s*\d+MHz)?)?)', name, re.I)
    if m: return m.group(1).strip()
    m = re.search(r'ram\s*([\d]+\s*gb)', name, re.I)
    return m.group(1).strip() if m else ''

def extract_storage(name: str, core: str, all_specs: str) -> str:
    for src in [core, all_specs]:
        s = _seg(src, 'ổ cứng', 'o cung', 'ssd', 'lưu trữ', 'storage')
        if s: return s.strip()[:120]
    m = re.search(r'(\d+\s*(?:TB|GB)\s*(?:SSD|HDD|NVMe|M\.2)?)', name, re.I)
    return m.group(1).strip() if m else ''

def infer_case_airflow(name: str, misc: str) -> str:
    n = name.lower()
    if re.search(r'gaming', n): return 'PC Gaming | Gaming'
    if re.search(r'văn phòng|van phong', n): return 'PC Văn Phòng | Văn phòng'
    if re.search(r'đồ họa|do hoa|render|3d', n): return 'PC Đồ Họa | Đồ họa'
    if re.search(r'\bai\b', n): return 'PC AI | AI'
    if re.search(r'server|workstation', n): return 'Workstation | Server'
    ff = _seg(misc, 'kiểu dáng', 'form factor')
    if ff:
        fl = ff.lower()
        if re.search(r'mini|nuc', fl): return 'Mini'
        if re.search(r'sff|slim', fl): return 'SFF'
        if re.search(r'tower', fl): return 'Tower'
    if re.search(r'\bnuc\b|\bmini\b', n): return 'Mini'
    if re.search(r'\bsff\b|\bslim\b', n): return 'SFF'
    return 'Tower'

def extract_sku(url: str) -> str:
    if not isinstance(url, str): return ''
    m = re.search(r'/([^/?]+)(?:\?|$)', url)
    return m.group(1)[:60] if m else ''

def is_pc_build(name: str) -> bool:
    n = str(name).lower()
    return bool(re.match(r'(bộ\s*(pc|máy|may)|bo\s*(pc|may)|máy tính|may tinh|^pc\s|ncpc|^bts\s|server\s|workstation\s|all\s*in\s*one)', n))

def process(df: pd.DataFrame) -> pd.DataFrame:
    records = []
    for _, row in df.iterrows():
        pname = str(row['product_name'])
        if not is_pc_build(pname): continue
        price = row.get('current_price', '')
        url = str(row.get('url', ''))
        core = str(row.get('Core_Specs', '') or '')
        misc = str(row.get('Misc_Specs', '') or '')
        all_specs = str(row.get('All_Specs', '') or '')
        records.append({
            'product_name': pname, 'sku': extract_sku(url), 'price': price,
            'product_url': url, 'brand': extract_brand(pname),
            'shop_name': row.get('source_shop', 'NguyenCongPC'),
            'category': 'PC_Bo', 'cpu_model': extract_cpu(pname, core, all_specs),
            'gpu_model': extract_gpu(pname, core, all_specs),
            'ram_capacity': extract_ram(pname, core, all_specs),
            'storage_config': extract_storage(pname, core, all_specs),
            'case_airflow': infer_case_airflow(pname, misc),
        })
    return pd.DataFrame(records)

# ═══════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    IN_DIR = r"D:\DACSM\02_data_processing\nguyencongPC\03_datatrain_Split"
    OUT_DIR = r"D:\DACSM\02_data_processing\nguyencongPC\04_datatrain_Extracted"
    
    if not os.path.exists(OUT_DIR): os.makedirs(OUT_DIR)
    
    input_path = os.path.join(IN_DIR, 'train_PC_BUILD.csv')
    output_path = os.path.join(OUT_DIR, 'TRAIN_READY_PC_Bo_NCPC.csv')

    print(f'▶ Loading: {input_path}')
    if not os.path.exists(input_path):
        print(f"❌ Lỗi: Không tìm thấy file {input_path}")
        return

    df_in = pd.read_csv(input_path)
    print(f'   {len(df_in)} rows loaded')
    print('▶ Processing ...')
    df_out = process(df_in)
    df_out.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f'✔ Saved: {output_path} ({len(df_out)} rows)')

if __name__ == '__main__':
    main()