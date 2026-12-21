"""Điểm hiệu năng tham chiếu cho CPU và GPU, dùng để xếp hạng cấu hình.

Giá trị là ước lượng tương đối, tổng hợp từ các bài đánh giá công khai, không phải kết quả đo trên máy này.
"""
import re

from pipeline.normalization import fold
from .power import gpu_chip

# Hiệu năng chơi game 1440p tương đối, RTX 4090 = 100.
GPU_PERF = {
    "5090":127,"5080":87,"5070ti":78,"5070":62,"5060ti":45,"5060":37,"5050":28,
    "4090":100,"4080super":80,"4080":79,"4070tisuper":72,"4070ti":67,"4070super":63,"4070":55,"4060ti":40,"4060":33,
    "3090ti":66,"3090":58,"3080ti":57,"3080":52,"3070ti":43,"3070":40,"3060ti":36,"3060":28,"3050":20,
    "2080ti":41,"2080super":35,"2080":33,"2070super":31,"2070":27,"2060super":26,"2060":23,
    "1660ti":19,"1660super":19,"1660":17,"1650super":15,"1650":12,
    "1080ti":29,"1080":22,"1070ti":20,"1070":18,"1060":13,"1050ti":8,"1050":6,"1030":3,"730":2,"710":1,
    "9070xt":75,"9070":66,"9060xt":42,
    "7900xtx":82,"7900xt":72,"7900gre":60,"7800xt":55,"7700xt":47,"7600xt":33,"7600":31,
    "6950xt":62,"6900xt":58,"6800xt":55,"6800":48,"6750xt":40,"6700xt":37,"6650xt":31,"6600xt":30,"6600":26,
    "6500xt":13,"6400":10,"5700xt":27,"5700":24,"5600xt":22,"5600":19,"5500xt":15,"580":14,"570":12,"560":7,"550":4,
    "b580":33,"b570":28,"a770":28,"a750":25,"a580":22,"a380":9,
}
# Hiệu năng đơn nhân tương đối theo thế hệ, Core i3-10105F = 100.
INTEL_GEN = {8:92,9:95,10:100,11:115,12:135,13:145,14:150}
RYZEN_SERIES = {1:80,2:80,3:95,4:95,5:120,7:145,8:140,9:160}
TIER = {"3":1.0,"5":1.02,"7":1.06,"9":1.09}
# (kiểu điểm CPU, trọng số CPU, trọng số GPU, dung lượng RAM đủ dùng GB)
USE_WEIGHTS = {
    "Văn phòng":("game",0.5,0.05,16),"Học tập":("game",0.5,0.05,16),"Lập trình":("multi",0.6,0.1,32),
    "Gaming eSports":("game",0.8,0.6,16),"Gaming AAA":("game",0.6,1.0,32),"Thiết kế đồ họa":("multi",0.5,0.6,32),
    "Dựng phim":("multi",0.8,0.6,32),"Render 3D":("multi",0.8,0.8,64),"AI và Machine Learning":("multi",0.3,1.0,64),
    "Streaming":("game",0.8,0.8,32),"Workstation":("multi",1.0,0.3,64),
}
GAMING = {"Gaming AAA","Gaming eSports","Streaming"}
# Mức điểm CPU đã đủ dùng. Vượt mức này không tăng điểm, để không dồn tiền vào CPU.
ENOUGH_CPU = {"Văn phòng":140,"Học tập":140}


def plain(name: str) -> str:
    """Tên viết thường không dấu, bỏ ký hiệu như ™ và ®."""
    return re.sub(r"[^a-z0-9.\s/-]"," ",fold(name))


def cpu_family(name: str) -> tuple[str, int | None]:
    """('intel', thế hệ) hoặc ('ryzen', dãy số đầu) khi đọc được từ tên CPU."""
    title = plain(name)
    if re.search(r"core\s*ultra\s*[3579][\s-]*2\d\d", title):
        return "intel", 15
    if match := re.search(r"\bi[3579][\s-]*(\d{4,5})", title):
        digits = match[1]
        return "intel", int(digits[:2] if len(digits) == 5 else digits[0])
    if match := re.search(r"ryzen\s*(?:threadripper\s*)?(?:pro\s*)?[3579]?\s*(?:pro\s*)?(\d)\d{3}", title):
        return "ryzen", int(match[1])
    return "other", None


def cpu_single(name: str) -> float:
    title = plain(name)
    kind, generation = cpu_family(name)
    tier = re.search(r"\b(?:i|ryzen\s*|ultra\s*)([3579])\b", title)
    factor = TIER.get(tier[1], 1.0) if tier else 1.0
    if kind == "intel":
        return (150 if generation == 15 else INTEL_GEN.get(generation, 75)) * factor
    if kind == "ryzen":
        if re.search(r"\b3[24]00g\b", title):  # APU 3000G dùng kiến trúc Zen+.
            return 80 * factor
        return RYZEN_SERIES.get(generation, 80) * (0.95 if "threadripper" in title else factor)
    if match := re.search(r"xeon.*\bv([234])\b", title):
        return {"2":60,"3":65,"4":70}[match[1]]
    if re.search(r"xeon\s*[el]5\d{3}\b", title):
        return 45
    if re.search(r"\bepyc\b", title):
        return 80
    if re.search(r"celeron|pentium|athlon", title):
        return 65
    return 75


def cpu_cores(item: dict) -> float:
    """Số nhân quy đổi. Nhân tiết kiệm điện của Intel từ thế hệ 12 tính bằng nửa nhân hiệu năng."""
    cores = item["specs"].get("cores")
    if not cores and (match := re.search(r"(\d+)\s*(?:nhan|cores?|c)\b", plain(item["name"]))):
        cores = int(match[1])
    cores = cores or 4
    kind, generation = cpu_family(item["name"])
    if kind == "intel" and generation and generation >= 12 and cores > 8:
        return 8 + 0.5 * (cores - 8)
    return cores


def cpu_game(item: dict) -> float:
    cores = cpu_cores(item)
    x3d = 1.15 if re.search(r"\d\s*x3d", plain(item["name"])) else 1.0
    return cpu_single(item["name"]) * x3d * (0.7 + 0.05 * min(cores, 8))


def cpu_multi(item: dict) -> float:
    """Chia 14 để CPU máy bàn mạnh nhất có điểm gần với điểm chơi game của nó."""
    return cpu_single(item["name"]) * cpu_cores(item) / 14


def gpu_points(item: dict) -> int:
    """RTX 4060 khoảng 100 điểm. GPU ngoài bảng được 0 điểm."""
    return 3 * GPU_PERF.get(gpu_chip(item["name"]), 0)


def performance(item: dict, use_case: str) -> int:
    mode, cpu_weight, gpu_weight, ram_need = USE_WEIGHTS.get(use_case, ("game",0.5,0.5,16))
    s, category = item["specs"], item["category"]
    if category == "cpu":
        raw = cpu_game(item) if mode == "game" else cpu_multi(item)
        return round(cpu_weight * min(raw, ENOUGH_CPU.get(use_case, raw)))
    if category == "gpu":
        bonus = 4 * s.get("vram_gb", 0) if use_case == "AI và Machine Learning" else 0
        return round(gpu_weight * gpu_points(item)) + bonus
    if category == "ram":
        return round(40 * min(s.get("capacity_gb", 0), ram_need) / ram_need)
    if category == "ssd":
        return round(15 * min(s.get("capacity_gb", 0), 2000) / 2000) + 5 * (s.get("interface") == "nvme")
    if category == "mainboard":
        return 3 * int(bool(s.get("wifi")))
    return 0
