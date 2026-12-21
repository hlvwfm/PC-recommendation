import pandas as pd
from bs4 import BeautifulSoup
import os

# --- CẤU HÌNH ---
XML_FILE = r"D:\DACSM\memoryzone\âsassaa.txt"  
OUTPUT_DIR = "data/input/mz"

def process_mz_sitemap():
    if not os.path.exists(XML_FILE):
        print(f"❌ Không tìm thấy file: {XML_FILE}")
        return

    print(f"🚀 Đang quét sâu và phân loại danh mục MemoryZone...")
    
    with open(XML_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    soup = BeautifulSoup(content, 'html.parser')
    url_tags = soup.find_all('url')

    # Định nghĩa quy tắc phân loại (Keywords Mapping)
    # Thứ tự ưu tiên: PC bộ nên để lên trước để tránh bị nhầm với linh kiện lẻ
    category_map = {
        "pc_build": ["pc-gaming", "pc-chuyen-dung", "workstation", "pc-dong-bo", "pc-mini", "intel-nuc", "apple-mac"],
        "laptop": ["laptop"],
        "monitor": ["man-hinh", "monitor"],
        "linhkien": ["cpu", "vi-xu-ly", "vga", "card-man-hinh", "ram", "ssd", "o-cung", "mainboard", "psu", "nguon", "case"]
    }

    # Khởi tạo dict chứa kết quả: { 'laptop': [], 'pc_build': [], ... }
    results = {cat: [] for cat in category_map}

    for tag in url_tags:
        loc_el = tag.select_one('loc')
        if not loc_el: continue
        
        url = loc_el.get_text().strip()
        url_lower = url.lower()
        
        # Lấy title ảnh để tăng độ chính xác
        title_el = tag.select_one('title')
        title = title_el.get_text().strip().lower() if title_el else ""

        # Duyệt qua các quy tắc để phân loại
        found = False
        for cat, keywords in category_map.items():
            if any(k in url_lower or k in title for k in keywords):
                # Check kỹ hơn cho PC Build để không bị dính vào Laptop
                if cat == "pc_build" and "laptop" in url_lower:
                    continue
                
                results[cat].append(url)
                found = True
                break # Tìm thấy rồi thì bỏ qua các cat phía sau

    # Lưu file tự động
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    print("-" * 50)
    print(f"{'DANH MỤC':<15} | {'SỐ LƯỢNG':<10} | {'FILE LƯU'}")
    print("-" * 50)

    for cat, links in results.items():
        if links:
            file_path = f"{OUTPUT_DIR}/urls_mz_{cat}.csv"
            pd.DataFrame(links, columns=['url']).to_csv(file_path, index=False, encoding='utf-8-sig')
            print(f"{cat.upper():<15} | {len(links):<10} | {file_path}")

    print("-" * 50)
    print(f"✅ HOÀN TẤT! Dữ liệu đã sẵn sàng để cào.")

if __name__ == "__main__":
    process_mz_sitemap()