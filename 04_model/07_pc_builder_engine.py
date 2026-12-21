import pandas as pd
from pathlib import Path
import random

# =============================================================================
# 1. CẤU HÌNH ĐƯỜNG DẪN 
# =============================================================================
CLUSTER_DIR = Path(__file__).resolve().parent / "clusters"

print("🚀 Đang khởi động PC Builder Engine...")

# =============================================================================
# 2. LOAD VÀ DỌN RÁC "LAPTOP" RA KHỎI KHO VẬT TƯ PC
# =============================================================================
# Đọc dữ liệu đã có nhãn tier_label
cpu_df  = pd.read_csv(CLUSTER_DIR / "CPU_clustered.csv")
main_df = pd.read_csv(CLUSTER_DIR / "MAINBOARD_clustered.csv")
vga_df  = pd.read_csv(CLUSTER_DIR / "VGA_clustered.csv")
psu_df  = pd.read_csv(CLUSTER_DIR / "NGUON_clustered.csv")
ram_df  = pd.read_csv(CLUSTER_DIR / "RAM_clustered.csv")

# XỬ LÝ LỖI MÀ BẠN VỪA PHÁT HIỆN: Lọc bỏ RAM Laptop (is_laptop == 1)
if 'is_laptop' in ram_df.columns:
    ram_df = ram_df[ram_df['is_laptop'] == 0]
else:
    # Nếu không có cột is_laptop, ta dùng Regex lọc chữ "Laptop" hoặc "SODIMM"
    ram_df = ram_df[~ram_df['product_name'].str.contains('Laptop|SODIMM', case=False, na=False)]

print(f"✅ Đã nạp kho vật tư. Số lượng RAM PC hợp lệ: {len(ram_df)} thanh.")

# =============================================================================
# 3. HÀM CHECK TƯƠNG THÍCH (HARD CONSTRAINTS)
# =============================================================================
def check_compatibility(cpu, main, ram, vga, psu):
    """Kiểm tra xem 5 linh kiện này có cắm vừa và chạy an toàn không."""
    
    # Luật 1: Socket CPU phải cắm vừa Mainboard
    if str(cpu['socket_clean']).strip() != str(main['socket_clean']).strip():
        return False
        
    # Luật 2: Mainboard hỗ trợ RAM DDR mấy thì phải mua đúng DDR đó
    # main['ram_gen'] là số (4 hoặc 5), ram['ram_type_enc'] cũng là số (4 hoặc 5)
    if float(main['ram_gen']) != float(ram['ram_type_enc']):
        return False
        
    # Luật 3: Tổng điện tiêu thụ (CPU + VGA) không được làm nổ Nguồn. Phải dư ra 100W an toàn.
    total_watt_needed = float(cpu['tdp_watt_c']) + float(vga['tdp_watt_c']) + 100
    if float(psu['watt']) < total_watt_needed:
        return False
        
    return True

# =============================================================================
# 4. THUẬT TOÁN TỐI ƯU HÓA TỔ HỢP TÌM KIẾM CẤU HÌNH (KNAPSACK / GREEDY)
# =============================================================================
def build_best_pc(budget, target_tier):
    print(f"\n⚙️ Khách yêu cầu: Ngân sách {budget:,} VNĐ - Phân khúc ưu tiên: {target_tier}")
    
    # MỞ RỘNG TÌM KIẾM: Nếu khách chọn Mid-Range, vẫn cho phép lấy đồ Entry để bù trừ chéo (VD: VGA Mid, CPU Entry)
    avail_cpus = cpu_df[cpu_df['tier_label'].str.contains(f"{target_tier}|Entry|Budget", case=False, na=False)]
    avail_mains = main_df[main_df['tier_label'].str.contains(f"{target_tier}|Entry|Budget", case=False, na=False)]
    avail_vgas = vga_df[vga_df['tier_label'].str.contains(f"{target_tier}|Entry|Budget", case=False, na=False)]
    
    best_build = None
    max_score = 0
    attempts = 0

    # SMART SEARCH: Dò tìm có định hướng (Chỉ tạo ra cấu hình tương thích 100%)
    while attempts < 5000: # Rút xuống 5000 vòng vì giờ vòng nào cũng chất lượng
        attempts += 1
        
        # 1. Bốc ngẫu nhiên 1 con CPU
        c = avail_cpus.sample(1).iloc[0]
        
        # 2. Lọc ngay Mainboard khớp Socket với con CPU vừa bốc
        valid_mains = avail_mains[avail_mains['socket_clean'].astype(str).str.strip() == str(c['socket_clean']).strip()]
        if valid_mains.empty: continue
        m = valid_mains.sample(1).iloc[0]
        
        # 3. Lọc ngay RAM khớp chuẩn DDR với cái Mainboard vừa bốc
        valid_rams = ram_df[ram_df['ram_type_enc'].astype(float) == float(m['ram_gen'])]
        if valid_rams.empty: continue
        r = valid_rams.sample(1).iloc[0]
        
        # 4. Bốc ngẫu nhiên 1 VGA
        v = avail_vgas.sample(1).iloc[0]
        
        # 5. Tính điện tiêu thụ và lọc Nguồn (PSU) đủ gánh
        total_watt_needed = float(c['tdp_watt_c']) + float(v['tdp_watt_c']) + 100
        valid_psus = psu_df[psu_df['watt'].astype(float) >= total_watt_needed]
        if valid_psus.empty: continue
        p = valid_psus.sample(1).iloc[0]
        
        # ---- ĐẾN ĐÂY ĐẢM BẢO 100% CẤU HÌNH ĐÃ TƯƠNG THÍCH ----
        
        # Tính tiền
        total_price = c['price'] + m['price'] + r['price'] + v['price'] + p['price']
        
        # Nếu vượt ngân sách thì bỏ qua
        if total_price > budget:
            continue
            
        # TÍNH ĐIỂM SỨC MẠNH (Tối ưu hóa)
        score = (float(c['cores']) * 10) + (float(c['boost_ghz']) * 5) + (float(v['vram_gb']) * 20)
        
        if score > max_score:
            max_score = score
            best_build = {
                'Score': score,
                'Total_Price': total_price,
                'CPU': c['product_name'],
                'MAIN': m['product_name'],
                'RAM': r['product_name'],
                'VGA': v['product_name'],
                'PSU': p['product_name']
            }

    return best_build

# Dưới cùng file test thử lại với phân khúc Entry:
if __name__ == "__main__":
    # SỬA LẠI TEST CASE: 16 Triệu thì nên test ở phân khúc "Entry"
    budget_1 = 16000000
    tier_1 = "Entry" 
    
    result = build_best_pc(budget_1, tier_1)
    
    # ... (giữ nguyên đoạn in kết quả) ...
    
    if result:
        print("\n🎉 ĐÃ TÌM THẤY CẤU HÌNH TỐI ƯU NHẤT TRONG TẦM GIÁ!")
        print(f"💰 Tổng tiền: {result['Total_Price']:,.0f} VNĐ (Ngân sách: {budget_1:,} VNĐ)")
        print(f"⚡ Điểm sức mạnh (Benchmark Score): {result['Score']}")
        print("-" * 50)
        print(f"🖥️  CPU  : {result['CPU']}")
        print(f"🎛️  MAIN : {result['MAIN']}")
        print(f"💾  RAM  : {result['RAM']}")
        print(f"🎮  VGA  : {result['VGA']}")
        print(f"🔌  PSU  : {result['PSU']}")
        print("-" * 50)
    else:
        print("\n❌ Rất tiếc, ngân sách này quá thấp để build máy Mid-Range, hoặc không có combo tương thích.")
