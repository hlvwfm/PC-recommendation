import pandas as pd
import os
import re

# --- CẤU HÌNH ĐƯỜNG DẪN CHÍNH XÁC ---
# File txt Bình đã để trong thư mục NGUYENCONG
INPUT_FILE = r"D:\DACSM\nguyencongPC\acb.txt" 
# Lưu các file url vào thư mục input bên trong NGUYENCONG
OUTPUT_DIR = r"D:\DACSM\nguyencongPC\data\input"

def process_nguyencong_links():
    print(f"📡 Đang bắt đầu xử lý file: {INPUT_FILE}")
    
    if not os.path.exists(INPUT_FILE):
        print(f"❌ Không tìm thấy file tại: {INPUT_FILE}")
        print("Bình kiểm tra lại xem tên file có đúng là acb.txt không nhé.")
        return

    # 1. Đọc nội dung file
    try:
        with open(INPUT_FILE, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
    except Exception as e:
        print(f"❌ Lỗi khi đọc file: {e}")
        return

    # 2. Dùng Regex để quét link
    all_urls = re.findall(r'https://nguyencongpc.vn/[^\s\t\n]+', content)
    all_urls = list(set([u.lower().strip() for u in all_urls]))
    
    print(f"🔍 Tìm thấy tổng cộng {len(all_urls)} đường dẫn tiềm năng.")

    # --- 3. QUY TẮC PHÂN LOẠI CHO ĐỒ ÁN (Fix keywords cho Nguyễn Công) ---
    category_map = {
        "pc_build": [
            "/pc-", "/bo-may-tinh", "/workstation", "/server", 
            "/mini-pc", "/may-tinh-do-hoa", "/may-tinh-nguyen-cong", "/bo-pc-"
        ],
        "laptop": ["/laptop", "/macbook"],
        "monitor": ["/man-hinh", "/monitor", "/lcd"],
        "linhkien": [
            "/cpu-", "/vga-", "/card-man-hinh", "/mainboard", 
            "/bo-mach-chu", "/ram-", "/o-cung-ssd", "/nguon-", "/vo-case", "/o-cung-hdd"
        ]
    }

    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR, exist_ok=True)

    results = {cat: [] for cat in category_map}
    ignored_count = 0

    # 4. Phân loại
    for url in all_urls:
        # Loại bỏ các link không chứa dữ liệu (tag, blog, khuyến mãi)
        if any(x in url for x in ["/tag/", "/category/", "/blog/", "/tin-tuc/", "/khuyen-mai", "/buildpc"]):
            ignored_count += 1
            continue

        found = False
        for cat, keywords in category_map.items():
            if any(k in url for k in keywords):
                # Loại trừ phụ kiện laptop
                if cat == "laptop" and any(x in url for x in ["balo", "tui-chong-soc", "sac-laptop", "chuot", "lot-chuot"]):
                    continue
                results[cat].append(url)
                found = True
                break
    
    # 5. Xuất file CSV
    print("-" * 60)
    print(f"🗑️ Đã lọc bỏ {ignored_count} link rác.")
    print("-" * 60)
    
    for cat, links in results.items():
        if links:
            unique_links = list(set(links))
            file_name = f"urls_nc_{cat}.csv"
            file_path = os.path.join(OUTPUT_DIR, file_name)
            pd.DataFrame(unique_links, columns=['url']).to_csv(file_path, index=False, encoding='utf-8-sig')
            print(f"📦 {cat.upper():<10}: {len(unique_links):>5} link -> {file_path}")
    
    print("-" * 60)
    print(f"✅ Xong rồi Bình ơi! File đã nằm trong: {OUTPUT_DIR}")

if __name__ == "__main__":
    process_nguyencong_links()