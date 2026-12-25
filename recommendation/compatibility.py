"""Kiểm tra quy tắc bằng thông số đã quan sát."""
from collections.abc import Callable
import math
import re

from .performance import cpu_family, has_graphics, plain
from .power import COOL_CPU_W, RESERVE_W, cooler_watts, cpu_watts, gpu_watts, recommended_psu

REQUIRED = ("cpu","mainboard","ram","gpu","ssd","psu","case","cooler")
# Thế hệ CPU mà chipset hỗ trợ ngay khi ra mắt. Thế hệ mới hơn có thể cần cập nhật BIOS.
NATIVE = {
    **dict.fromkeys(("H310","B360","H370","Z370","Q370"),{("intel",8)}), **dict.fromkeys(("B365","Z390"),{("intel",8),("intel",9)}),
    **dict.fromkeys(("H410","B460","H470","Z490"),{("intel",10)}), **dict.fromkeys(("H510","B560","H570","Z590"),{("intel",10),("intel",11)}),
    **dict.fromkeys(("H610","B660","H670","Z690"),{("intel",12)}), **dict.fromkeys(("B760","H770","Z790"),{("intel",12),("intel",13)}),
    **dict.fromkeys(("H810","B860","Z890"),{("intel",15)}),
    **dict.fromkeys(("A320","B350","X370"),{("ryzen",1)}), **dict.fromkeys(("B450","X470"),{("ryzen",1),("ryzen",2)}),
    **dict.fromkeys(("A520","B550"),{("ryzen",3)}), "X570":{("ryzen",2),("ryzen",3)},
    **dict.fromkeys(("A620","B650","B650E","X670","X670E"),{("ryzen",7)}),
    **dict.fromkeys(("B840","B850","X870","X870E"),{("ryzen",7),("ryzen",8),("ryzen",9)}),
}
# Chipset cùng socket nhưng hãng chipset hoặc hãng bo mạch không công bố hỗ trợ thế hệ CPU này cho mọi mẫu.
# Nguồn: Intel 000058324, danh sách CPU của ASUS và NZXT (xem 2026-12-24).
DOUBTFUL = {
    **dict.fromkeys(("H410","B460"),{("intel",11)}), **dict.fromkeys(("A520","B550"),{("ryzen",1),("ryzen",2)}),
    **dict.fromkeys(("H310","B360","B365","Z370","Z390"),{("intel",6),("intel",7)}),
}
# Mức RAM an toàn cho mỗi khe khi bo mạch không ghi dung lượng tối đa.
SAFE_GB_PER_SLOT = {"DDR3":8,"DDR4":16,"DDR5":32}
LABELS = {"cpu":"CPU","mainboard":"Bo mạch chủ","ram":"RAM","gpu":"GPU","ssd":"Ổ lưu trữ","psu":"Bộ nguồn","case":"Vỏ máy","cooler":"Tản nhiệt"}


def make_rule(key: str, label: str, a, b, predicate: Callable, mismatch: str, missing: str = "Chưa đủ thông tin để xác nhận.") -> dict:
    if a is None or b is None:
        return {"key":key,"label":label,"status":"unknown","message":missing}
    ok = predicate(a,b)
    return {"key":key,"label":label,"status":"compatible" if ok else "incompatible",
            "message":"Đã đối chiếu thông số." if ok else mismatch}


def form(value: str) -> str:
    return value.replace("-","").replace(" ","").replace("MICROATX","MATX").replace("MINIITX","ITX")


def connectors(source: str | None, *, explicit_count:bool=False) -> dict[str,int] | None:
    """Số đầu cấp nguồn theo loại 6, 8 (gồm 6+2) và 16 chân (12VHPWR, 12V-2x6). {} là GPU không cần nguồn phụ."""
    if not source:
        return None
    if re.search(r"khong\s+(?:can\s+)?(?:cap\s+)?nguon\s+phu|no\s+(?:external|additional|auxiliary)\s+power",plain(source)):
        return {}
    value=re.sub(r"\([^)]*\)"," ",source.replace("\u200e","")).upper().replace("×","X").replace("CHÂN","PIN").replace("+ ","+")
    value=re.sub(r"\b([68])\s*\+\s*([68])\s*[- ]?PIN",r"\1-PIN+\2-PIN",value)
    tags=r"12V-2X6|12VHPWR|12\+4\s*[- ]?PIN|16\s*[- ]?PIN|6\+2\s*[- ]?PIN|[68]\s*[- ]?PIN"
    counted,loose={},{}
    for match in re.finditer(r"\b(?:(\d+)\s*[X*]\s*)?("+tags+r")(?:\s*[\)\]]?\s*[X*]\s*(\d+))?\b",value):
        count=match[1] or match[3]
        if explicit_count and not count:
            return None
        type_="16" if re.match(r"1[26]",match[2]) else "8" if match[2][0]=="8" or "6+2" in match[2] else "6"
        found=counted if count else loose
        found[type_]=found.get(type_,0)+int(count or 1)
    # Một đầu cắm thường được ghi hai lần, ví dụ "1x 16-pin ... 12V-2x6". Số ghi rõ được ưu tiên.
    return {**loose,**counted} or None


def adapter_plugs(required:dict,available:dict,watts:int|None=None) -> int:
    """GPU 16 chân đi kèm cáp chuyển từ đầu 8 chân. Mỗi đầu 8 chân cấp 150 W theo chuẩn PCIe.
    Không rõ công suất GPU thì tính 600 W, mức cao nhất của đầu 16 chân."""
    short=max(0,required.get("16",0)-available.get("16",0))
    return short and short*math.ceil((watts or 600)/required["16"]/150)


def connector_fit(required:dict,available:dict,watts:int|None=None) -> bool:
    spare_8=available.get("8",0)-required.get("8",0)-max(0,required.get("6",0)-available.get("6",0))
    return spare_8>=0 and spare_8>=adapter_plugs(required,available,watts)


def pair_checks(left: str, a: dict, right: str, b: dict, count: int = 1, gpu_w: int | None = None) -> list[dict]:
    pair = (left,right)
    if pair == ("cpu","mainboard"):
        return [make_rule("socket","Socket CPU và bo mạch chủ",a.get("socket"),b.get("socket"),
                       lambda x,y:x==y,f"Socket CPU {a.get('socket')} khác socket bo mạch chủ {b.get('socket')}.")]
    if pair == ("mainboard","ram"):
        module_count = b.get("modules")
        capacity = b.get("capacity_gb")
        total = capacity * count if capacity else None
        safe = a.get("ram_slots") and SAFE_GB_PER_SLOT.get(a.get("ddr")) and a["ram_slots"]*SAFE_GB_PER_SLOT[a["ddr"]]
        if not a.get("max_ram_gb") and safe and total and total <= safe:
            capacity_rule = {"key":"ram_capacity","label":"Dung lượng RAM","status":"compatible",
                             "message":"Trong mức an toàn theo số khe và chuẩn RAM của bo mạch."}
        else:
            capacity_rule = make_rule("ram_capacity","Dung lượng RAM",a.get("max_ram_gb"),total,
                      lambda x,y:y<=x,"Dung lượng RAM vượt giới hạn của bo mạch.",
                      "Bo mạch chưa ghi dung lượng RAM tối đa. Hãy xem trang nhà sản xuất.")
        return [
            make_rule("ddr","Chuẩn RAM",a.get("ddr"),b.get("ddr"),lambda x,y:x==y,
                      f"Bo mạch dùng {a.get('ddr')}, RAM dùng {b.get('ddr')}."),
            make_rule("ram_slots","Số khe RAM",a.get("ram_slots"),module_count * count if module_count else None,
                      lambda x,y:y<=x,"Số thanh RAM vượt số khe."),
            capacity_rule,
            make_rule("desktop_memory","Kiểu thanh RAM",True,b.get("form_factor"),
                      lambda _,v:v!="SODIMM","RAM SO-DIMM dùng cho laptop. Hãy kiểm tra khe RAM của bo mạch desktop.")
        ]
    if pair == ("mainboard","case"):
        return [make_rule("board_case","Kích thước bo mạch và vỏ",a.get("form_factor"),b.get("supported_form_factors"),
                 lambda x,y:form(x) in map(form,y),"Vỏ máy không hỗ trợ kích thước bo mạch này.")]
    if pair == ("gpu","case"):
        return [make_rule("gpu_length","Khoảng trống lắp GPU",a.get("length_mm"),b.get("gpu_max_mm"),lambda x,y:x<=y,
                  "Chiều dài GPU vượt giới hạn của vỏ máy.",
                  "Cửa hàng chưa ghi chiều dài GPU hoặc chiều dài GPU tối đa của vỏ. Hãy so trên trang nhà sản xuất.")]
    if pair == ("gpu","psu"):
        need = a.get("power_connectors")
        required, available = connectors(need), connectors(b.get("gpu_connectors"),explicit_count=True)
        if required == {}:
            return [{"key":"gpu_power","label":"Đầu cấp nguồn GPU","status":"compatible","message":"GPU không cần đầu cấp nguồn phụ."}]
        rule = make_rule("gpu_power","Đầu cấp nguồn GPU",required,available,lambda x,y:connector_fit(x,y,gpu_w),
                         "Chưa có đủ đầu cấp nguồn GPU theo cấu hình đầu cắm đã ghi nhận.",
                         "Cửa hàng chưa ghi số đầu cấp nguồn PCIe của bộ nguồn."+(f" GPU cần: {need}." if need else ""))
        if rule["status"]=="compatible" and (plugs := adapter_plugs(required,available,gpu_w)):
            rule["message"] = f"Bộ nguồn không có đầu 16 chân. Dùng cáp chuyển đi kèm GPU, cắm vào {plugs} đầu 8 chân."
        return [rule]
    if pair == ("psu","case"):
        if not b.get("psu_forms") and a.get("form_factor")=="ATX" and b.get("case_size") in {"mid","full"}:
            form_rule = {"key":"psu_case","label":"Kích thước bộ nguồn và vỏ","status":"compatible",
                         "message":"Vỏ Mid/Full Tower dùng bộ nguồn ATX tiêu chuẩn."}
        elif not b.get("psu_forms") and a.get("form_factor")=="ATX" and "ATX" in (b.get("supported_form_factors") or []):
            form_rule = {"key":"psu_case","label":"Kích thước bộ nguồn và vỏ","status":"compatible",
                         "message":"Vỏ nhận bo mạch ATX nên theo chuẩn ATX có chỗ cho bộ nguồn ATX."}
        else:
            form_rule = make_rule("psu_case","Kích thước bộ nguồn và vỏ",a.get("form_factor"),b.get("psu_forms"),
                           lambda kind,forms:kind in forms,"Vỏ máy không hỗ trợ chuẩn bộ nguồn này.",
                           "Cửa hàng chưa ghi chuẩn bộ nguồn hoặc cỡ vỏ máy.")
        length_rule = make_rule("psu_length","Khoảng trống bộ nguồn",a.get("length_mm"),b.get("psu_max_mm"),
                           lambda length,limit:length<=limit,"Bộ nguồn dài hơn khoảng trống của vỏ.",
                           "Cửa hàng chưa ghi chiều dài bộ nguồn. Bộ nguồn ATX dài trên 180 mm nên kiểm tra với vỏ.")
        # Chuẩn ATX quy định bộ nguồn sâu 140 mm, nên vỏ nhận nguồn ATX luôn có đủ chỗ cho bộ nguồn dài 140 mm.
        if (length_rule["status"]=="unknown" and form_rule["status"]=="compatible" and a.get("form_factor")=="ATX"
                and a.get("length_mm") and a["length_mm"]<=140):
            length_rule = {"key":"psu_length","label":"Khoảng trống bộ nguồn","status":"compatible",
                           "message":"Bộ nguồn dài 140 mm, đúng kích thước chuẩn ATX mà vỏ hỗ trợ."}
        return [length_rule,form_rule]
    if pair == ("cpu","cooler"):
        socket, listed = a.get("socket"), b.get("sockets")
        # Cửa hàng có khi chỉ chép phần Intel hoặc phần AMD của danh sách, nên thiếu hẳn một hãng thì chưa kết luận.
        if socket and listed and (all(x.startswith("LGA") for x in listed) if socket.startswith("AM")
                                  else socket.startswith("LGA") and all(x.startswith("AM") for x in listed)):
            listed = None
        # LGA1851 dùng cùng vị trí lỗ bắt tản nhiệt với LGA1700. Nguồn: Intel 000099700, Noctua (xem 2026-12-25).
        return [make_rule("cooler_socket","Socket tản nhiệt",socket,listed,lambda x,y:x in y or x=="LGA1851" and "LGA1700" in y,
                  "Danh sách socket của tản nhiệt không có socket CPU này.",
                  "Cửa hàng chưa ghi đủ socket của tản nhiệt. Hãy xem trên trang nhà sản xuất.")]
    if pair == ("cooler","case"):
        radiator = a.get("radiator_mm")
        if radiator:
            slots = [int(x) for x in re.findall(r"\b(\d{3})\s*(?:mm)?\b", b.get("radiator_support",""))]
            # Vị trí ghi "lên đến 360 mm" cũng lắp được radiator 240 hoặc 120 mm cùng cỡ quạt 120 mm. Tương tự với quạt 140 mm.
            fan = 140 if radiator%140==0 and radiator%120 else 120
            return [make_rule("radiator","Kích thước radiator",radiator,slots or None,
                       lambda x,y:any(size>=x and size%fan==0 for size in y),
                       "Không có vị trí lắp radiator cỡ này trong thông số vỏ máy.")]
        rule = make_rule("cooler_height","Chiều cao tản nhiệt",a.get("height_mm"),b.get("cooler_max_mm"),
                  lambda x,y:x<=y,"Tản nhiệt vượt chiều cao hỗ trợ của vỏ máy.",
                  "Cửa hàng chưa ghi chiều cao tản nhiệt hoặc giới hạn của vỏ. Hãy so trên trang nhà sản xuất.")
        # Chiều cao không vượt cạnh lớn nhất của tản nhiệt, dù cửa hàng ghi kích thước theo thứ tự nào.
        bound, limit = a.get("height_max_mm"), b.get("cooler_max_mm")
        if rule["status"]=="unknown" and bound and limit and bound<=limit:
            rule = {"key":"cooler_height","label":"Chiều cao tản nhiệt","status":"compatible",
                    "message":f"Cạnh lớn nhất của tản nhiệt là {bound} mm, không vượt chiều cao {limit} mm mà vỏ hỗ trợ."}
        return [rule]
    if left == "mainboard" and right in {"ssd","hdd"}:
        interface = b.get("interface")
        slots = a.get("m2_slots") if interface=="nvme" else a.get("sata_ports") if interface=="sata" else None
        return [make_rule("storage_" + right,"Cổng lưu trữ",slots,count,lambda x,y:x>=y,"Không đủ cổng lưu trữ.")]
    return []


PAIRS = (("cpu","mainboard"),("mainboard","ram"),("mainboard","case"),("gpu","case"),("gpu","psu"),("psu","case"),
         ("cpu","cooler"),("cooler","case"),("mainboard","ssd"),("mainboard","hdd"))
# Thông số mà các quy tắc tương thích cần đến, ngoài socket và chuẩn RAM.
RULE_FIELDS = {"mainboard":("form_factor","ram_slots","max_ram_gb","m2_slots","sata_ports"),"ram":("modules",),
               "gpu":("length_mm","power_connectors"),"psu":("form_factor","length_mm","gpu_connectors"),
               "case":("supported_form_factors","case_size","gpu_max_mm","cooler_max_mm","psu_max_mm"),
               "cooler":("height_mm","height_max_mm","radiator_mm")}


def evidence(item: dict) -> int:
    """Số thông số cần cho quy tắc mà linh kiện có ghi. Đầu cấp nguồn GPU chỉ tính khi đọc được."""
    specs = item["specs"]
    return sum(specs.get(key) is not None and (key!="power_connectors" or connectors(specs[key]) is not None)
               for key in RULE_FIELDS.get(item["category"],()))


def chipset(board: dict) -> str | None:
    match = re.search(r"\b([ABHQXZ]\d{3}E?)\b", (board["specs"].get("chipset") or "").upper())
    return match[1] if match else None


def doubtful_pair(cpu: dict, board: dict) -> bool:
    """Cặp CPU và chipset phải xem danh sách CPU của đúng mẫu bo mạch, nên không tự đề xuất."""
    name, chip = cpu.get("name",""), chipset(board)
    # Ryzen 3 3200G và 5 3400G dùng Zen+: ASUS có ghi hỗ trợ trên A520 và B550, hãng khác có thể không.
    return cpu_family(name) in DOUBTFUL.get(chip,()) or chip in {"A520","B550"} and bool(re.search(r"\b3[24]00ge?\b",plain(name)))


def bios_rule(cpu: dict, board: dict) -> dict:
    label = "Danh sách CPU và phiên bản BIOS"
    chip = chipset(board)
    native = NATIVE.get(chip)
    family = cpu_family(cpu.get("name",""))
    if doubtful_pair(cpu,board):
        return {"key":"bios","label":label,"status":"unknown",
                "message":f"Chipset {chip} có thể không hỗ trợ CPU này. Xem danh sách CPU hỗ trợ của đúng mẫu bo mạch trước khi mua."}
    if native is None or family[1] is None:
        return {"key":"bios","label":label,"status":"unknown",
                "message":"Kiểm tra danh sách CPU hỗ trợ và BIOS theo đúng phiên bản bo mạch chủ."}
    if family in native:
        return {"key":"bios","label":label,"status":"compatible","message":f"Chipset {chip} hỗ trợ sẵn thế hệ CPU này."}
    return {"key":"bios","label":label,"status":"warning",
            "message":f"Chipset {chip} ra mắt trước hoặc khác thế hệ CPU này: có thể cần cập nhật BIOS. Hỏi cửa hàng trước khi mua."}


def cooling_rule(cpu: dict, cooler: dict) -> dict:
    """CPU nóng cần tản nhiệt đủ lớn. Tản nhỏ vẫn lắp được nhưng CPU sẽ giảm xung, nên chỉ cảnh báo."""
    rule = {"key":"cooling","label":"Khả năng làm mát CPU"}
    need, have = cpu_watts(cpu), cooler_watts(cooler["specs"])
    if need <= COOL_CPU_W or have and have >= need:
        return {**rule,"status":"compatible","message":"Tản nhiệt phù hợp với công suất của CPU."}
    if have is None:
        return {**rule,"status":"unknown","message":f"CPU có thể tỏa {need} W. Cửa hàng chưa ghi cỡ tản nhiệt để đối chiếu."}
    return {**rule,"status":"warning","message":f"CPU có thể tỏa {need} W, tản nhiệt cỡ này hợp với khoảng {have} W. Nên chọn tản nhiệt lớn hơn."}


def desktop_specs(item: dict) -> dict:
    """RAM không ghi kiểu thanh: tên không nhắc laptop hoặc SO-DIMM thì coi là RAM máy bàn."""
    specs = item["specs"]
    if item["category"]=="ram" and not specs.get("form_factor") and not re.search(r"laptop|notebook|so-?dimm",plain(item.get("name",""))):
        return {**specs,"form_factor":"DIMM"}
    return specs


def evaluate(items: list[dict], budget: int | None) -> dict:
    by_category = {item["category"]:item for item in items}
    if "hdd" in by_category and "ssd" not in by_category:
        required = tuple(x if x!="ssd" else "hdd" for x in REQUIRED)
    else:
        required = REQUIRED
    no_card = "gpu" not in by_category and "cpu" in by_category and has_graphics(by_category["cpu"])
    if no_card:
        required = tuple(x for x in required if x!="gpu")
    missing = [LABELS[x] if x in LABELS else "Ổ lưu trữ" for x in required if x not in by_category]
    checks = []
    for left,right in PAIRS:
        if left in by_category and right in by_category:
            checks.extend(pair_checks(left,desktop_specs(by_category[left]),right,desktop_specs(by_category[right]),by_category[right]["quantity"],
                                      gpu_watts(by_category[left]) if left=="gpu" else None))
            if (left,right)==("cpu","mainboard") and checks[-1]["status"]=="compatible":
                checks.append(bios_rule(by_category["cpu"],by_category["mainboard"]))
            if (left,right)==("cpu","cooler"):
                checks.append(cooling_rule(by_category["cpu"],by_category["cooler"]))
    if no_card:
        checks.append({"key":"display","label":"Xuất hình không cần card rời","status":"warning",
                       "message":"CPU có đồ họa tích hợp. Hãy kiểm tra bo mạch có cổng HDMI hoặc DisplayPort."})
    power = None
    if {"cpu","psu"}<=by_category.keys() and (no_card or "gpu" in by_category):
        gpu = 0 if no_card else gpu_watts(by_category["gpu"])
        power = cpu_watts(by_category["cpu"])+gpu+RESERVE_W if gpu is not None else None
        checks.append(make_rule("psu","Công suất nguồn dự kiến",power,by_category["psu"]["specs"].get("wattage"),
                     lambda want,have:want<=have,"Công suất nguồn thấp hơn mức dự kiến."))
        wanted, wattage = 0 if no_card else recommended_psu(by_category["gpu"]), by_category["psu"]["specs"].get("wattage")
        if wanted and wattage and checks[-1]["status"]=="compatible":
            checks.append({"key":"psu_recommended","label":"Mức nguồn đề nghị cho GPU","status":"compatible" if wattage>=wanted else "warning",
                           "message":f"Trang sản phẩm thường đề nghị nguồn {wanted} W cho GPU này."
                                     +("" if wattage>=wanted else f" Nguồn {wattage} W đủ theo mức dự kiến nhưng dư ít.")})
    sata=[item for item in items if item["category"] in {"ssd","hdd"} and item["specs"].get("interface")=="sata"]
    if len(sata)>1 and "mainboard" in by_category:
        checks.append(make_rule("sata_total","Tổng số cổng SATA",sum(item["quantity"] for item in sata),
                     by_category["mainboard"]["specs"].get("sata_ports"),lambda want,have:want<=have,
                     "Tổng số ổ SATA vượt số cổng đã ghi nhận."))
    total = sum(item["price"]*item["quantity"] for item in items if item["price"] is not None)
    incomplete = any(item["price"] is None for item in items)
    if budget is not None:
        checks.append(make_rule("budget","Ngân sách",total,budget,lambda x,y:x<=y,"Phần giá đã biết vượt ngân sách."))
        if incomplete and total <= budget:
            checks[-1].update(status="unknown",message="Một hoặc nhiều linh kiện chưa có giá.")
    if len(items) != len(by_category):
        checks.append({"key":"duplicates","label":"Số nhóm linh kiện","status":"incompatible","message":"Chọn một mẫu cho mỗi nhóm tương thích."})
    # Vượt ngân sách không phải là không tương thích, nên dòng ngân sách không tính vào kết luận chung.
    found = {x["status"] for x in checks if x["key"]!="budget"}
    status = "incompatible" if "incompatible" in found else "unknown" if missing or "unknown" in found else "compatible"
    return {"items":items,"status":status,"checks":checks,"missing":missing,"total":total,
            "known_total":not incomplete,"remaining":budget-total if budget is not None and not incomplete else None,
            "estimated_psu_w":power}
