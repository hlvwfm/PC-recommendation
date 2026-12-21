import pandas as pd
from bs4 import BeautifulSoup
import requests
import os

# --- CẤU HÌNH ĐƯỜNG DẪN CHÍNH XÁC ---
# Sử dụng đường dẫn tuyệt đối để không bị nhầm sang thư mục của GearVN
OUTPUT_DIR = r"D:\DACSM\HACOM\data\output"
SITEMAPS = [
    "https://hacom.vn/sitemap-product-1.xml",
    "https://hacom.vn/sitemap-product-2.xml"
]

def process_hacom_links():
    all_items = []
    print(f"📡 Đang kết nối tới server Hacom...")
    
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    
    for sitemap_url in SITEMAPS:
        try:
            response = requests.get(sitemap_url, headers=headers, timeout=30)
            soup = BeautifulSoup(response.content, 'xml')
            urls = soup.find_all('url')
            
            for url_tag in urls:
                loc = url_tag.find('loc').text.lower() if url_tag.find('loc') else ""
                # Lấy thêm title từ thẻ image để phân loại chính xác
                title = url_tag.find('image:title').text.lower() if url_tag.find('image:title') else ""
                
                if loc:
                    all_items.append({'url': loc, 'title': title})
            
            print(f"✅ Đã tải xong dữ liệu từ: {sitemap_url}")
        except Exception as e:
            print(f"❌ Lỗi: {e}")

    # --- PHÂN LOẠI DỰA TRÊN CẢ URL VÀ TITLE ---
    results = {
        "laptop": [],
        "pc_build": [],
        "monitor": [],
        "linhkien": []
    }

    for item in all_items:
        u = item['url']
        t = item['title']
        combined = f"{u} {t}"

        # 1. PC Nguyên Bộ (Hacom có rất nhiều máy bộ Gaming/Văn phòng)
        if any(k in combined for k in ["pc-gaming", "pc-workstation", "pc-dong-bo", "máy tính để bàn", "pc đồ họa", "mini pc", "nuc"]):
            if "màn hình" not in t: # Tránh lấy nhầm màn hình lẻ
                results["pc_build"].append(u)
                continue

        # 2. Laptop
        if any(k in combined for k in ["laptop", "macbook"]):
            if not any(x in combined for x in ["balo", "túi chống sốc", "sạc laptop", "pin laptop"]):
                results["laptop"].append(u)
                continue

        # 3. Màn hình (Sửa lỗi chỉ ra 2 link)
        if any(k in combined for k in ["màn hình", "monitor", "lcd"]):
            results["monitor"].append(u)
            continue

        # 4. Linh kiện
        lk_keywords = ["cpu-", "vga-", "card màn hình", "mainboard", "bo mạch chủ", "ram-", "o-cung-ssd", "nguồn máy tính", "vỏ case"]
        if any(k in combined for k in lk_keywords):
            results["linhkien"].append(u)

    # --- XUẤT FILE VÀO THƯ MỤC YÊU CẦU ---
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        
    print("-" * 60)
    print(f"📂 Thư mục xuất file: {OUTPUT_DIR}")
    print("-" * 60)
    
    for cat, links in results.items():
        if links:
            links = list(set(links)) # Xóa link trùng
            file_path = os.path.join(OUTPUT_DIR, f"urls_hc_{cat}.csv")
            pd.DataFrame(links, columns=['url']).to_csv(file_path, index=False, encoding='utf-8-sig')
            print(f"📦 {cat.upper():<10}: {len(links):>5} link")
    print("-" * 60)

if __name__ == "__main__":
    process_hacom_links()