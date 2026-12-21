"""Chuẩn hóa dữ liệu nguồn mà không điền giả thông số tương thích."""
import hashlib
import json
import re
import unicodedata
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

CATEGORIES = {
    "cpu": "Bộ vi xử lý", "gpu": "Card đồ họa", "mainboard": "Bo mạch chủ",
    "ram": "Bộ nhớ RAM", "ssd": "Ổ cứng SSD", "hdd": "Ổ cứng HDD",
    "psu": "Bộ nguồn", "case": "Vỏ máy", "cooler": "Tản nhiệt", "monitor": "Màn hình",
}
SOURCES = {
    "gearvn": ("GearVN", "https://gearvn.com", "01_data_collection/gearvn/data/output/gearvn/gv_linhkien_full.csv", "01_data_collection/gearvn/data/output/gearvn/gv_monitor_full.csv"),
    "hacom": ("HACOM", "https://hacom.vn", "01_data_collection/HACOM/data/output/hc_linhkien_details.csv", "01_data_collection/HACOM/data/output/hc_monitor_details.csv"),
    "phongvu": ("Phong Vũ", "https://phongvu.vn", "01_data_collection/phongvu/raw_data/linh_kien_may_tinh_full_data.csv", "01_data_collection/phongvu/raw_data/man_hinh_full_data.csv"),
    "memoryzone": ("MemoryZone", "https://memoryzone.com.vn", "01_data_collection/memoryzone/data/mz_linhkien_full.csv", "01_data_collection/memoryzone/data/mz_monitor_full.csv"),
    "nguyencongpc": ("Nguyễn Công PC", "https://nguyencongpc.vn", "01_data_collection/nguyencongPC/data/output/nc_linhkien_full.csv", "01_data_collection/nguyencongPC/data/output/nc_monitor_full.csv"),
}
MERGED = {
    "CPU": "cpu", "VGA": "gpu", "MAINBOARD": "mainboard", "RAM": "ram",
    "SSD_HDD": "storage", "NGUON": "psu", "CASE_RAW": "case", "COOLER": "cooler", "MONITOR": "monitor",
}


def clean(value: object) -> str:
    value = " ".join(unicodedata.normalize("NFC", str(value or "")).split())
    return "" if value.casefold() in {"nan", "none", "n/a", "null", "unknown", "-", "-1"} else value


def fold(value: str) -> str:
    value = value.casefold().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def safe_url(value: str) -> str:
    try:
        u = urlsplit(clean(value))
        if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password:
            return ""
        return urlunsplit((u.scheme, u.netloc.lower(), u.path.rstrip("/"), "", ""))[:2048]
    except ValueError:
        return ""


def retailer_for(url: str) -> str | None:
    host = urlsplit(url).hostname or ""
    for code, (_, website, *_) in SOURCES.items():
        domain = urlsplit(website).hostname or ""
        if host == domain or host.endswith("." + domain):
            return code
    return None


def money(value: object) -> int | None:
    s = fold(clean(value)).replace("vnd", "").replace("₫", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):
        s = re.sub(r"\D", "", s)
    if not re.fullmatch(r"\d+(?:\.0+)?", s):
        return None
    amount = int(s.split(".")[0])
    return amount if 0 < amount <= 10**10 else None


def number(value: object) -> int | None:
    match = re.search(r"\b(\d{1,6})(?:[.,]\d+)?\b", clean(value))
    return int(match[1]) if match and int(match[1]) > 0 else None


def capacity(value: str) -> int | None:
    match = re.search(r"\b(\d+(?:[.,]\d+)?)\s*(TB|GB)\b", value, re.I)
    if not match:
        return None
    return int(float(match[1].replace(",", ".")) * (1024 if match[2].upper() == "TB" else 1))


def sockets(value: str) -> list[str]:
    pattern = r"(?<![A-Z0-9])(?:(?:FCLGA|LGA|SOCKET)[\s:-]*)([0-9]{4}(?:-[13])?)\b|(?<![A-Z0-9])(?:AMD[\s-]*)?(AM[345]\+?|TR4|STRX4|STR5|SP3|SP5|FM2\+?)(?![A-Z0-9])"
    return sorted({("LGA" + m[1]) if m[1] else m[2] for m in re.finditer(pattern, value.upper())})


BOARD_SOCKET = {
    **{name: "LGA1700" for name in ("H610", "B660", "B760", "H670", "H770", "Z690", "Z790", "W680", "Q670")},
    **{name: "LGA1851" for name in ("H810", "B860", "Z890", "W880", "Q870")},
    **{name: "LGA1200" for name in ("H410", "H510", "B460", "B560", "H470", "H570", "Z490", "Z590")},
    **{name: "AM4" for name in ("A320", "A520", "B350", "B450", "B550", "X370", "X470", "X570")},
    **{name: "AM5" for name in ("A620", "B650", "B650E", "B850", "B840", "X670", "X670E", "X870", "X870E")},
}
CHIPSET = re.compile(r"(?<![A-Z0-9])(" + "|".join(sorted(BOARD_SOCKET, key=len, reverse=True)) + r")(?=$|[^A-Z0-9]|M\b|I\b|M(?=[-_]))")


def category_for(value: str, name: str) -> str | None:
    kind, title = fold(value), fold(name)
    known = {
        "cpu": "cpu", "gpu": "gpu", "vga": "gpu", "mainboard": "mainboard",
        "ram": "ram", "ssd": "ssd", "hdd": "hdd", "nguon": "psu", "psu": "psu",
        "case": "case", "cooler": "cooler", "cooling": "cooler", "tan nhiet": "cooler",
        "monitor": "monitor", "man hinh": "monitor",
    }
    if kind in known:
        return known[kind]
    if kind in {"storage", "ssd/hdd", "ssd_hdd"}:
        return "hdd" if re.search(r"\bhdd\b|\b7200\s*rpm\b", title) and not re.search(r"\bssd\b", title) else "ssd" if re.search(r"\bssd\b|\bnvme\b", title) else None
    return None


def title_category(name: str) -> str | None:
    title = fold(name)
    prefixes = {"mainboard": r"bo mach (?:chu|chinh)\b|mainboard\b|motherboard\b",
                "cooler": r"tan nhiet\b|cpu cooler\b",
                "cpu": r"bo vi xu ly\b|cpu\b",
                "gpu": r"card man hinh\b|card do hoa\b|vga\b",
                "ram": r"ram\b|bo nho ram\b", "psu": r"nguon\b|psu\b",
                "ssd": r"(?:o cung )?ssd\b", "hdd": r"(?:o cung )?hdd\b",
                "case": r"vo may\b|vo case\b|case\b",
                "monitor": r"man hinh\b|monitor\b"}
    return next((key for key, pattern in prefixes.items() if re.match(pattern,title)), None)


def excluded_product(name: str) -> bool:
    """Loại phụ kiện, máy hoàn chỉnh và dịch vụ gắn nhầm vào nhóm linh kiện."""
    title = fold(name)
    return bool(re.match(r"(?:bo oc|oc vit|cap chuyen|cap noi|cap tin hieu|cap man hinh|"
                         r"day cap|day noi|dau chuyen|tui vai|tui bao ve|hop dung|hop bao ve|"
                         r"box (?:di dong|ssd|hdd|o cung|gan ngoai)|quat (?:case|vo case|tan nhiet|vo may|pc)|"
                         r"keo tan nhiet|pad tan nhiet|gia do|de do|bo chuyen|combo|"
                         r"pc(?:\s|$)|laptop(?:\s|$)|may tinh (?:bo|de ban|dong bo)|"
                         r"phu kien|day nguon|bo dung|card mo rong|bo chia|adapter|hop o cung|dich vu|bao hanh)\b",title))


def spec_fields(category: str, name: str, row: dict, url: str) -> dict:
    try:
        raw = json.loads(row.get("specifications") or "{}")
    except (TypeError, ValueError):
        raw = {}
    raw = raw if isinstance(raw, dict) else {}
    normalized = {fold(clean(key).rsplit(">", 1)[-1]).strip(): clean(val) for key, val in raw.items()}

    def field(*keys: str) -> str:
        return next((x for k in keys if (x := clean(row.get(k)) or normalized.get(fold(k), ""))), "")

    text = name + " " + url.rsplit("/", 1)[-1]
    explicit_socket = sockets(field("socket", "CPU Socket", "Socket CPU", "sockets supported"))
    title_socket = sockets(text)
    socket = (title_socket or explicit_socket)
    socket = socket[0] if len(socket) == 1 else None
    if title_socket and explicit_socket and title_socket != explicit_socket:
        socket = None

    chipset_match = CHIPSET.search(name.upper()) if category == "mainboard" else None
    chipset = chipset_match[1] if chipset_match else field("chipset", "Chipset chính").upper()
    expected_socket = BOARD_SOCKET.get(chipset) if category == "mainboard" else None
    if expected_socket and socket and expected_socket != socket:
        socket = None
    elif expected_socket and not title_socket and not explicit_socket:
        socket = expected_socket

    ram_sources = field("ram_type", "Loại RAM", "Chuẩn RAM", "Memory Type", "Bộ nhớ hỗ trợ")
    title_ddr = sorted(set(re.findall(r"\bDDR[345]\b", name.upper())))
    spec_ddr = sorted(set(re.findall(r"\bDDR[345]\b", ram_sources.upper())))
    ram = title_ddr or spec_ddr
    ddr = ram[0] if len(ram) == 1 and not (title_ddr and spec_ddr and title_ddr != spec_ddr) else None

    forms = lambda value: sorted({m.replace("MICRO-ATX", "MATX").replace("MICRO ATX", "MATX").replace("MINI ITX", "MINI-ITX") for m in re.findall(r"(?<![A-Z])(?:MICRO[- ]ATX|MINI[- ]ITX|M-?ATX|E-?ATX|ATX|ITX)(?![A-Z])", value.upper())})
    form = forms(field("form_factor", "kích thước bo mạch", "form factor", "kích cỡ")) or forms(name)
    supported = forms(field("supported_mainboards", "Mainboard hỗ trợ", "Hỗ trợ bo mạch chủ", "Motherboard Support"))
    core_field = field("Số nhân", "Số lõi", "Lõi bộ xử lý (P+E) 17")
    core_title = re.search(r"\b(\d{1,2})\s*(?:nhân|cores?|c)\b",name,re.I)
    cores = number(core_field) or (int(core_title[1]) if core_title else None)
    watt_title = re.search(r"\b(\d{2,4})\s*W\b", name, re.I)
    watt = int(watt_title[1]) if watt_title else number(field("wattage", "Công suất", "Output Power"))
    interface_text = field("interface", "Chuẩn giao tiếp", "Giao tiếp", "form_factor") + " " + name
    interface = "nvme" if re.search(r"\bNVMe\b|\bPCIe\b",interface_text,re.I) else "sata" if re.search(r"\bSATA\b",interface_text,re.I) else None
    ram_kit = re.search(r"\b([1248])\s*[x×*]\s*(\d+)\s*GB", name, re.I)
    gpu_memory = field("vram_capacity","Dung lượng bộ nhớ","Bộ nhớ")
    title_memory = re.search(r"\b(\d{1,3})\s*(?:GB\b|G(?=\b|D[34567]))",name,re.I)
    vram = int(title_memory[1]) if title_memory else capacity(gpu_memory) or (number(gpu_memory) if gpu_memory.isdigit() else None)
    vram = vram if vram and vram<=192 else None
    cooler_type = field("cooler_type","Loại tản nhiệt")
    liquid = bool(re.search(r"\baio\b|tan nuoc|liquid|water",fold(name+" "+cooler_type)))
    radiator = number(field("radiator_size","Kích thước radiator")) if liquid else None
    psu_forms = lambda value: sorted(set(re.findall(r"\b(?:SFX-L|SFX|TFX|ATX)\b",value.upper())))
    psu_type = psu_forms(field("form_factor","Kiểu nguồn","Chuẩn nguồn") or name)
    wireless = fold(field("wifi_bluetooth","Kết nối không dây","Wi-Fi / Bluetooth") + " " + name)
    case_type = fold(field("case_type","Loại vỏ","Kiểu case") + " " + name)
    enclosure = next((key for key,pattern in {"sff":r"\bsff\b|\bsmall form factor\b","mini":r"\bmini[ -]+tower\b",
                     "mid":r"\bmid[ -]+tower\b","full":r"\bfull[ -]+tower\b"}.items() if re.search(pattern,case_type)),None)
    shared = {"socket": socket, "ddr": ddr}
    specs = {
        "cpu": {**shared, "cores": cores, "tdp_w": number(field("tdp_watt", "TDP", "Công suất cơ bản của bộ xử lý (W)")), "igpu": field("igpu", "Đồ họa tích hợp") or None},
        "gpu": {"vram_gb": vram, "tdp_w": number(field("tdp_watt","TDP","Công suất tiêu thụ")), "length_mm": number(field("length_mm","Chiều dài card","Card length")), "power_connectors": field("power_connectors","Đầu cấp nguồn","Power Connectors") or None},
        "mainboard": {**shared, "chipset": chipset or None, "form_factor": form[0] if len(form)==1 else None, "ram_slots": number(field("ram_slots","Số khe RAM","Khe cắm bộ nhớ")), "max_ram_gb": number(field("max_ram_gb","Dung lượng RAM tối đa")), "m2_slots": number(field("m2_slots","Số khe M.2")), "sata_ports": number(field("sata_ports","Số cổng SATA")), "wifi": True if re.search(r"\bwi[ -]?fi\b",wireless) and not re.search(r"\bkhong (?:co )?wi[ -]?fi\b",wireless) else None,
                      "bluetooth":True if re.search(r"\bbluetooth\s*[3456](?:\.\d)?\b",wireless) else None},
        "ram": {"ddr": ddr, "capacity_gb": capacity(name) or capacity(field("capacity","Dung lượng")) or (int(ram_kit[1])*int(ram_kit[2]) if ram_kit else None), "modules": int(ram_kit[1]) if ram_kit else number(field("kit_type")), "form_factor": "SODIMM" if re.search(r"SO[- ]?DIMM|laptop",name,re.I) else "DIMM" if re.search(r"\bdesktop\b|\bUDIMM\b",name,re.I) else None},
        "psu": {"wattage": watt, "form_factor": psu_type[0] if len(psu_type)==1 else None,
                "length_mm": number(field("PSU Length","Chiều dài bộ nguồn")), "efficiency": field("efficiency_rating","Hiệu suất") or None,
                "gpu_connectors": field("Đầu nối PCIe","PCIe Connectors","Đầu cấp nguồn VGA") or None},
        "case": {"supported_form_factors": supported or None, "gpu_max_mm": number(field("gpu_length_max","Chiều dài VGA tối đa","Max GPU Length")), "cooler_max_mm": number(field("cpu_cooler_height_max","Chiều cao tản nhiệt CPU tối đa")), "radiator_support": field("radiator_support","Hỗ trợ radiator") or None,
                 "psu_max_mm": number(field("psu_length_max","Chiều dài PSU tối đa")), "psu_forms":psu_forms(field("PSU Form Factors","Hỗ trợ loại nguồn","Chuẩn nguồn hỗ trợ")) or None,
                 "case_size":enclosure},
        "cooler": {"sockets": sockets(field("socket_support","Socket hỗ trợ","CPU Socket Support") + " " + name) or None, "height_mm": number(field("Chiều cao tản nhiệt","Cooler Height")), "radiator_mm": radiator, "type": cooler_type or ("Tản nước" if liquid else None)},
        "ssd": {"capacity_gb": capacity(name) or capacity(field("capacity","Dung lượng")), "interface": interface, "form_factor": field("form_factor") or None},
        "hdd": {"capacity_gb": capacity(name) or capacity(field("capacity","Dung lượng")), "interface": interface, "form_factor": field("form_factor") or None},
        "monitor": {"refresh_hz": number(field("refresh_rate","Tần số quét")), "resolution": field("resolution","Độ phân giải") or None, "panel": field("panel_type","Tấm nền") or None},
    }[category]
    model = field("Model", "Tên model", "Mã model", "MPN")
    return {"specs": {k: v for k, v in specs.items() if v is not None}, "brand": field("brand", "Thương hiệu", "Hãng sản xuất"), "model": model}


BRANDS = {b.casefold(): b for b in ("Intel", "AMD", "ASUS", "MSI", "Gigabyte", "ASRock", "NVIDIA", "Corsair", "Kingston", "Samsung", "Cooler Master", "Western Digital", "Seagate", "Lexar", "TeamGroup", "Zotac", "Colorful", "DeepCool", "NZXT", "Thermalright", "Acer", "LG", "Dell", "Crucial", "G.Skill", "ADATA")}
BRAND_RE = re.compile(r"(?<!\w)(" + "|".join(re.escape(x) for x in BRANDS) + r")(?!\w)",re.I)


def normalize(raw: dict, extra: dict) -> tuple[dict | None, str | None]:
    name = clean(raw.get("product_name") or raw.get("name") or extra.get("product_name"))
    url = safe_url(raw.get("url") or raw.get("product_url") or extra.get("product_url") or "")
    if excluded_product(name):
        return None, "accessory_or_bundle"
    kind = title_category(name) or category_for(extra.get("_category", ""), name) or category_for(clean(raw.get("category")), name)
    if kind is None:
        return None, "unsupported_category"
    if not name or not url:
        return None, "missing_identity"
    source = retailer_for(url)
    if source is None:
        return None, "unsupported_host"
    parsed = spec_fields(kind, name, {**extra, **{k:v for k,v in raw.items() if clean(v)}}, url)
    brand = parsed["brand"]
    if not brand and (match := BRAND_RE.search(name)):
        brand = match[1]
    brand = BRANDS.get(brand.casefold(), brand)[:80] or None
    price = money(raw.get("current_price") if "current_price" in raw else raw.get("price"))
    if price is None and not raw:
        price = money(extra.get("current_price") or extra.get("price"))
    original = money(raw.get("original_price"))
    listed = original if price and original and original >= price else None
    stock_base = fold(clean(raw.get("stock_status")))
    stock = "out" if stock_base=="out" or re.search(r"het hang|out.of.stock|ngung", stock_base) else "in" if stock_base=="in" or re.search(r"con hang|in.stock|san hang", stock_base) else "unknown"
    try:
        observed_at = datetime.fromisoformat(clean(raw.get("scraped_at") or raw.get("updated_at"))) if raw else None
    except ValueError:
        observed_at = None
    return {"name": name[:500], "url": url, "url_key": digest(source + "|" + url), "source": source,
            "category": kind, "match_key": digest(kind + "|" + name.casefold()), "brand": brand,
            "model": parsed["model"][:160] or None, "sku": clean(raw.get("sku") or raw.get("product_code") or extra.get("sku"))[:120] or None,
            "image_url": safe_url(raw.get("image_url") or "") or None, "specs": parsed["specs"],
            "price": price, "list_price": listed, "stock": stock, "observed_at": observed_at}, None
