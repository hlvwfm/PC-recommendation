import pandas as pd
import re

# 1. Đường dẫn file CSV của Bình
file_path = r"D:\DACSM\02_data_processing\phongvu\phongvu_master_clean.csv"

print("🔍 Đang rà soát và lấp đầy các ô SKU bị thiếu từ URL...")
df = pd.read_csv(file_path, encoding='utf-8-sig', on_bad_lines='skip')

# Đảm bảo file có cột sku
if 'sku' not in df.columns:
    df['sku'] = None

# 2. Hàm kiểm tra và vá lỗi SKU
def fill_missing_sku(row):
    current_sku = str(row['sku'])
    
    # Nếu ô SKU đã có dữ liệu hợp lệ -> Làm sạch đuôi .0 rồi trả về, KHÔNG móc từ URL nữa
    if current_sku.lower() not in ['nan', 'none', ''] and len(current_sku) > 2:
        if current_sku.endswith('.0'):
            current_sku = current_sku[:-2]
        return current_sku.strip()
        
    # NẾU Ô SKU BỊ TRỐNG -> Móc số từ đuôi URL (sau chữ 's')
    url = str(row.get('url', ''))
    match = re.search(r's(\d+)$', url.lower())
    if match:
        return match.group(1)
        
    return current_sku

# 3. Áp dụng hàm ghi đè thẳng vào cột 'sku' hiện tại
df['sku'] = df.apply(fill_missing_sku, axis=1)

# 4. Ghi đè lại file cũ
df.to_csv(file_path, index=False, encoding='utf-8-sig')

print("✅ Hoàn tất! Cột 'sku' đã được vá kín chỗ hổng và gọt sạch đuôi .0")