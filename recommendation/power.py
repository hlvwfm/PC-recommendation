"""Công suất tham chiếu của card đồ họa, dùng khi nhà bán lẻ không ghi TDP."""
import re

from pipeline.normalization import fold

# Công suất toàn card (W) theo chip. Lấy mức cao khi chip có nhiều phiên bản.
GPU_WATTS = {
    "5090":575,"5080":360,"5070ti":300,"5070":250,"5060ti":180,"5060":150,"5050":130,
    "4090":450,"4080super":320,"4080":320,"4070tisuper":285,"4070ti":285,"4070super":220,"4070":200,"4060ti":165,"4060":115,
    "3090ti":450,"3090":350,"3080ti":350,"3080":350,"3070ti":290,"3070":220,"3060ti":200,"3060":170,"3050":130,
    "2080ti":260,"2080super":250,"2080":225,"2070super":215,"2070":185,"2060super":175,"2060":185,
    "1660ti":120,"1660super":125,"1660":120,"1650super":100,"1650":75,
    "1080ti":250,"1080":180,"1070ti":180,"1070":150,"1060":120,"1050ti":75,"1050":75,"1030":30,"730":49,"710":25,
    "9070xt":304,"9070":220,"9060xt":182,
    "7900xtx":355,"7900xt":315,"7900gre":260,"7800xt":263,"7700xt":245,"7600xt":190,"7600":165,
    "6950xt":335,"6900xt":300,"6800xt":300,"6800":250,"6750xt":250,"6700xt":230,"6650xt":180,"6600xt":160,"6600":132,
    "6500xt":107,"6400":53,"5700xt":225,"5700":180,"5600xt":160,"5600":150,"5500xt":130,"580":185,"570":150,"560":80,"550":50,
    "b580":190,"b570":150,"a770":225,"a750":225,"a580":185,"a380":75,
}
# Công suất nguồn (W) mà trang sản phẩm đề nghị cho cả máy, lấy trung vị theo chip rồi làm tròn lên bội số của 50.
# Nguồn: 1.110 dòng thông số card ở Phong Vũ, MemoryZone, Nguyễn Công PC và HACOM. Chip có dưới 3 mẫu thì bỏ qua.
GPU_PSU_W = {
    "5090":1000,"5080":850,"5070ti":750,"5070":650,"5060ti":600,"5060":550,"5050":550,
    "4090":1000,"4080super":850,"4080":850,"4070tisuper":750,"4070ti":750,"4070super":700,"4070":650,"4060ti":550,"4060":550,
    "3090ti":850,"3090":800,"3080ti":750,"3080":800,"3070ti":750,"3070":650,"3060ti":650,"3060":550,"3050":550,
    "2060super":550,"2060":500,"1660ti":450,"1660super":450,"1650":300,"1050ti":300,"1030":300,"730":300,"710":300,
    "9070xt":850,"9070":750,"9060xt":550,"7900xtx":800,"7900xt":750,"7800xt":700,"7700xt":700,"7600":550,
    "6950xt":850,"6900xt":850,"6800":650,"6750xt":650,"6700xt":650,"6650xt":500,"6600xt":500,"6600":500,"6500xt":400,"6400":350,
}
CPU_DEFAULT_W = 125
RESERVE_W = 100
CHIP = re.compile(r"\b(?:rtx|gtx|gt|rx|arc)[\s-]*([ab]?\d{3,4})(?!\d)[\s-]*(ti[\s-]*super|ti|super|xtx|xt|gre)?(?![a-z])",re.I)


def gpu_chip(name: str) -> str | None:
    """Tên chip có trong bảng, ví dụ '4070tisuper'."""
    for number,suffix in CHIP.findall(fold(name)):
        number = number.lower()
        variant = number+re.sub(r"[\s-]","",suffix).lower()
        if variant in GPU_WATTS:
            return variant
        if number in GPU_WATTS:
            return number
    return None


def gpu_watts(item: dict) -> int | None:
    """Mức lớn hơn giữa TDP đã ghi nhận và bảng tham chiếu. None khi không có cả hai."""
    return max(item["specs"].get("tdp_w") or 0,GPU_WATTS.get(gpu_chip(item.get("name","")),0)) or None


def recommended_psu(card: dict) -> int:
    """Mức nguồn thường được đề nghị cho card, 0 khi không có dữ liệu."""
    chip = gpu_chip(card.get("name",""))
    # RTX 3050 6 GB là chip khác bản 8 GB, trung vị của 17 mẫu là 450 W.
    return 450 if chip=="3050" and card["specs"].get("vram_gb")==6 else GPU_PSU_W.get(chip,0)


# Công suất tối đa (W) của các dòng CPU tiêu thụ cao, theo công bố của Intel/AMD. Ryzen 7 X3D dùng PPT 162 W, Ryzen đời trước 142 W.
# Lấy dòng khớp đầu tiên, nên bản K đứng trước bản thường.
CPU_HIGH_W = ((r"threadripper",350),(r"\bi[79][\s-]*1[2-4]\d{3}k",253),(r"\bi[79][\s-]*1[01]\d{3}k",250),(r"ultra\s*[79][\s-]*2\d\dk",250),
              (r"\bi[79][\s-]*1[01]\d{3}",224),(r"\bi[79][\s-]*1[34]\d{3}",219),(r"\bi9[\s-]*12\d{3}",202),(r"\bi7[\s-]*12\d{3}",180),
              (r"ultra\s*[79][\s-]*2\d\d",182),(r"\bi5[\s-]*1[2-4]\d{3}k",181),(r"ryzen\s*9\s*[79]\d{3}",170),
              (r"ryzen\s*7\s*[79]8[05]0x3d",162),(r"ultra\s*5[\s-]*2\d\dk",159),
              (r"ryzen\s*(?:9\s*[35]\d{3}|7\s*(?:5800|7700)x)",142))


def cpu_watts(item: dict) -> int:
    """Mức lớn hơn giữa TDP đã ghi nhận và bảng trên, vì cửa hàng có khi chỉ ghi công suất cơ bản."""
    title = fold(item.get("name",""))
    known = next((watts for pattern,watts in CPU_HIGH_W if re.search(pattern,title)),0)
    return max(item["specs"].get("tdp_w") or 0,known) or CPU_DEFAULT_W


# CPU không vượt mức này thì tản nhiệt đúng socket là đủ.
COOL_CPU_W = 130


def cooler_watts(specs: dict) -> int | None:
    """Nhiệt của CPU (W) mà tản nhiệt đáp ứng, ước lượng theo cỡ vì cửa hàng ít khi ghi TDP của tản nhiệt."""
    if radiator := specs.get("radiator_mm"):
        return 350 if radiator >= 360 else 280 if radiator >= 240 else 180
    if height := specs.get("height_mm") or specs.get("height_max_mm"):
        return 230 if height >= 160 else 200 if height >= 150 else COOL_CPU_W
    return None
