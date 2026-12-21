import pandas as pd
import os

def merge_csv_files(master_path, scraped_path, output_path):
    # 1. Đọc file
    print("Đang đọc dữ liệu...")
    df_master = pd.read_csv(master_path)
    df_scraped = pd.read_csv(scraped_path)

    # 2. Làm sạch tên cột để khớp (đảm bảo không có khoảng trắng thừa)
    df_master.columns = df_master.columns.str.strip()
    df_scraped.columns = df_scraped.columns.str.strip()

    # 3. Gộp dữ liệu
    # df_master có cột 'url', df_scraped có cột 'product_url'
    print("Đang gộp dữ liệu...")
    merged_df = pd.merge(
        df_master,
        df_scraped[['product_url', 'thong_so_ky_thuat_core', 'thong_so_chi_tiet']],
        left_on='url',
        right_on='product_url',
        how='left'
    )

    # 4. Loại bỏ cột product_url trùng lặp sau khi merge
    if 'product_url' in merged_df.columns:
        merged_df = merged_df.drop(columns=['product_url'])

    # 5. Lưu file
    merged_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    print(f"✅ Gộp thành công! File mới đã lưu tại: {output_path}")

if __name__ == "__main__":
    # Thay đổi tên file nếu cần
    master = r"D:\DACSM\02_data_processing\gearvn\gearvn_master_clean.csv"
    scraped = r"D:\DACSM\02_data_processing\gearvn\gearvn_full_data_20260520.csv"
    output = r"D:\DACSM\02_data_processing\gearvn\gearvn_final_merged.csv"

    merge_csv_files(master, scraped, output)
