import os
import re
import json
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

print("🚀 PIPELINE START: ĐANG DUYỆT 11 FOLDER ĐỂ GOM DATA 4 SHOP...")

# ══════════════════════════════════════════════════════════
# CẤU HÌNH ĐƯỜNG DẪN GỐC CỦA SẾP
# ══════════════════════════════════════════════════════════
DATA_DIR = r"D:\DACSM\03_data_train" 
OUTPUT_DIR = os.path.join(DATA_DIR, "05_FINAL_4_SHOPS_READY")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 11 Linh kiện chuẩn khớp 100% với tên 11 Folder của sếp
COMPONENTS = ["LAPTOP", "CPU", "GPU", "MAINBOARD", "RAM", "STORAGE", "PSU", "COOLING", "MONITOR", "CASE", "PC_BUILD"]
BASE_COLS = ['product_name', 'sku', 'price', 'product_url', 'brand', 'shop_name', 'category']

# Hàm chuẩn hóa tên cột và làm sạch text thô cục bộ từng shop
def clean_and_standardize(df, comp_type, file_name):
    if df.empty: return df
    df.columns = [str(c).lower().strip() for c in df.columns]
    
    # Từ điển map toàn bộ các kiểu đặt tên cột dị biệt của 4 shop về 1 chuẩn
    col_map = {
        'url': 'product_url', 'current_price': 'price', 'product_code': 'sku', 'source_shop': 'shop_name',
        'mã sp': 'sku', 'mã sản phẩm': 'sku', 'giá': 'price', 'giá bán': 'price', 'link': 'product_url'
    }
    df.rename(columns=col_map, inplace=True)
    
    # Ép cột giá về số nguyên sạch (bỏ chữ đ, dấu chấm rác)
    if 'price' in df.columns:
        df['price'] = df['price'].astype(str).str.replace(r'[^\d.]', '', regex=True)
        df['price'] = pd.to_numeric(df['price'], errors='coerce')
        df = df[df['price'] > 0]
        
    # Tự động vá tên Shop dựa vào tên file nếu file thô bị thiếu cột shop_name
    if 'shop_name' not in df.columns or df['shop_name'].isnull().all() or df['shop_name'].astype(str).str.contains('Unknown').any():
        f_name_lower = file_name.lower()
        if 'hacom' in f_name_lower: df['shop_name'] = 'HACOM'
        elif 'memoryzone' in f_name_lower or 'mmz' in f_name_lower: df['shop_name'] = 'MemoryZone'
        elif 'phongvu' in f_name_lower or 'pv' in f_name_lower: df['shop_name'] = 'PhongVu'
        elif 'nguyencong' in f_name_lower or 'ncpc' in f_name_lower: df['shop_name'] = 'NguyenCongPC'
        else: df['shop_name'] = 'Retailer_Shop'
        
    if 'category' not in df.columns: df['category'] = comp_type
    if 'brand' not in df.columns: df['brand'] = 'Unknown'
    if 'sku' not in df.columns: df['sku'] = 'N/A'
    
    # Xóa trùng lặp ngay từ bước đọc file nhỏ
    df = df.drop_duplicates(subset=['sku', 'product_name'], keep='first')
    return df

# Tiến hành quét cấu trúc folder
comp_buckets = {c: [] for c in COMPONENTS}

for root, dirs, files in os.walk(DATA_DIR):
    if "05_FINAL" in root: continue # Bỏ qua folder đích để không bị lặp
        
    for file in files:
        file_upper = file.upper()
        if "GEARVN" in file_upper: continue # Loại bỏ tạm thời GearVN để giữ tiến độ 5 ngày
            
        if file.endswith('.csv'):
            file_path = os.path.join(root, file)
            folder_name_upper = os.path.basename(root).upper()
            
            # Khớp file vào đúng 1 trong 11 ngăn linh kiện
            matched_comp = None
            for comp in COMPONENTS:
                if comp in folder_name_upper or comp in file_upper or (comp == "GPU" and "VGA" in folder_name_upper) or (comp == "STORAGE" and "SSD" in folder_name_upper):
                    matched_comp = comp
                    break
            
            if matched_comp:
                try:
                    df_sub = pd.read_csv(file_path, low_memory=False)
                    df_sub = clean_and_standardize(df_sub, matched_comp, file)
                    if not df_sub.empty:
                        comp_buckets[matched_comp].append(df_sub)
                except Exception as e:
                    print(f"⚠ Lỗi đọc file {file}: {e}")

# Đóng gói ra 11 file lớn và 1 file JSON Master duy nhất
json_master_dataset = {}
print("\n📦 TIẾN HÀNH ĐÚC KẾT DỮ LIỆU ĐỒNG BỘ...")

for comp in COMPONENTS:
    list_dfs = comp_buckets[comp]
    if list_dfs:
        merged_df = pd.concat(list_dfs, ignore_index=True)
        # Xóa trùng lặp chéo giữa sản phẩm các shop
        merged_df = merged_df.drop_duplicates(subset=['sku', 'product_name'], keep='first')
        
        # 1. Xuất 11 file CSV Master lớn vào folder 05
        csv_out_name = f"FINAL_4SHOPS_{comp}.csv"
        csv_out_path = os.path.join(OUTPUT_DIR, csv_out_name)
        merged_df.to_csv(csv_out_path, index=False, encoding='utf-8-sig')
        print(f"  ✓ [Folder {comp:9s}]: Gộp thành công {len(merged_df):>4d} dòng → {csv_out_name}")
        
        # 2. Đưa vào cấu trúc Dict chuẩn để nén ra JSON (Xử lý NaN thành None tránh lỗi cú pháp)
        merged_df_clean = merged_df.replace({np.nan: None})
        json_master_dataset[comp] = merged_df_clean.to_dict(orient="records")
    else:
        print(f"  ⚠ [Folder {comp:9s}]: Không có dữ liệu.")
        json_master_dataset[comp] = []

# 3. Xuất file JSON Master Tối Thượng duy nhất của đồ án
json_out_path = os.path.join(OUTPUT_DIR, "MASTER_DATASET_4SHOPS.json")
with open(json_out_path, 'w', encoding='utf-8') as f:
    json.dump(json_master_dataset, f, ensure_ascii=False, indent=4)

print(f"\n🎉 HOÀN THÀNH XUẤT SẮC! Hệ thống đã tự động gộp xong hoàn chỉnh!")
print(f"💾 Sếp vào kiểm tra thành phẩm tại: {OUTPUT_DIR}")