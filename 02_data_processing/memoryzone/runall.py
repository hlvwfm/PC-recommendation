import os
from component_standardizer import BatchStandardizer

# 1. Đường dẫn gốc (Sửa lại tên biến cho thống nhất là INPUT_DIR và OUTPUT_DIR)
INPUT_DIR = r"D:\DACSM\02_data_processing\memoryzone\memory\linhkien\Phan_Loai_Linh_Kien"
OUTPUT_DIR = r"D:\DACSM\02_data_processing\memoryzone\memory\linhkien"

# 2. Danh sách linh kiện
jobs = [
    {"component": "CPU",       "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_CPU.csv"),       "mode": "AUTO"},
    {"component": "Mainboard", "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_Mainboard.csv"), "mode": "AUTO"},
    {"component": "VGA",       "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_VGA.csv"),       "mode": "AUTO"},
    {"component": "RAM",       "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_RAM.csv"),       "mode": "AUTO"},
    {"component": "SSD_HDD",   "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_Storage.csv"),   "mode": "AUTO"},
    {"component": "Nguon",     "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_Nguon.csv"),     "mode": "AUTO"},
    {"component": "Tan_Nhiet", "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_Cooler.csv"),   "mode": "AUTO"},
    {"component": "Vo_Case",   "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_Case.csv"),       "mode": "AUTO"},
    {"component": "Man_Hinh",  "input": os.path.join(INPUT_DIR, "RAW_MemoryZone_ManHinh.csv"),    "mode": "AUTO"},
]

# 3. Chạy hệ thống
if __name__ == "__main__":
    batch = BatchStandardizer(output_dir=OUTPUT_DIR)
    batch.run(jobs)