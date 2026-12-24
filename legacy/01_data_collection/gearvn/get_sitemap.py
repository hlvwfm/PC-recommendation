import pandas as pd
from bs4 import BeautifulSoup
import requests
import os

# --- CẤU HÌNH ---
SITEMAPS = [f"https://gearvn.com/sitemap_products_{i}.xml" for i in range(1, 6)]
OUTPUT_DIR = "data/input/gearvn"

def process_gearvn_links():
    all_data = []
    print(f"🚀 Đang quét 5 sitemap của GearVN (vui lòng đợi)...")
    
    headers = {'User-Agent': 'Mozilla/5.0'}
    
    for sitemap_url in SITEMAPS:
        try:
            response = requests.get(sitemap_url, headers=headers, timeout=20)
            soup = BeautifulSoup(response.content, 'xml')
            urls = soup.find_all('url')
            for url in urls:
                loc = url.find('loc').text if url.find('loc') else ""
                if loc:
                    all_data.append(loc.lower())
            print(f"✅ Đã tải xong: {sitemap_url}")
        except Exception as e:
            print(f"❌ Lỗi tại {sitemap_url}: {e}")

    # --- QUY TẮC PHÂN LOẠI GEARVN ---
    category_map = {
        "pc_build": ["pc-g-vn", "gaming-pc", "workstation-pc", "may-bo-gearvn", "pc-van-phong"],
        "laptop": ["laptop-", "macbook"],
        "monitor": ["man-hinh", "monitor", "lcd-"],
        "linhkien": ["cpu-", "vga-", "card-man-hinh", "bo-mach-chu", "mainboard", "ram-", "o-cung-ssd", "psu-", "nguon-"]
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    results = {cat: [] for cat in category_map}

    for url in all_data:
        for cat, keywords in category_map.items():
            if any(k in url for k in keywords):
                # Ưu tiên PC Build không dính vào Laptop
                if cat == "pc_build" and "laptop" in url: continue
                results[cat].append(url)
                break 

    # Xuất file CSV
    print("-" * 50)
    for cat, links in results.items():
        if links:
            file_path = f"{OUTPUT_DIR}/urls_gv_{cat}.csv"
            pd.DataFrame(links, columns=['url']).to_csv(file_path, index=False, encoding='utf-8-sig')
            print(f"📦 {cat.upper():<10}: {len(links):>5} link -> {file_path}")
    print("-" * 50)

if __name__ == "__main__":
    process_gearvn_links()