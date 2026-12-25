"""Chuẩn hóa dữ liệu nguồn mà không điền giả thông số tương thích."""
import hashlib
import json
import re
import unicodedata
from datetime import datetime
from functools import lru_cache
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


@lru_cache(maxsize=5000)
def fold(value: str) -> str:
    # Bỏ ký hiệu nhãn hiệu trước, vì NFKD đổi ™ thành chữ "tm" dính vào tên.
    value = re.sub(r"\s*[™®©]\s*", " ", value.replace("\u00ad", "")).casefold().replace("đ", "d")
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


UNIT = r"(mm|cm|centimet\w*)?"
DIMENSION = re.compile(r"(\d+(?:\.\d+)?)\s*" + UNIT + r"\s*(?:\([^)]*\))?\s*[x×*]\s*(\d+(?:\.\d+)?)\s*" + UNIT
                       + r"\s*(?:\([^)]*\))?(?:\s*[x×*]\s*(\d+(?:\.\d+)?)\s*" + UNIT + r")?")


def all_dimensions(value: object) -> list[list[float]]:
    """Mọi nhóm kích thước dạng a x b (x c), đổi về mm."""
    text = fold(clean(value)).replace(",", ".")
    groups = []
    for match in DIMENSION.finditer(text):
        sizes = [float(x) for x in match.groups()[0::2] if x]
        units = " ".join(x for x in match.groups()[1::2] if x) + " " + text[match.end():match.end() + 12]
        groups.append([x * 10 for x in sizes] if re.search(r"\bcm\b|centimet", units) else sizes)
    return groups


def dimensions(value: object) -> list[float] | None:
    """Nhóm kích thước đầu tiên."""
    return next(iter(all_dimensions(value)), None)


def limit_mm(value: object, low: float, high: float, largest: bool = False) -> int | None:
    """Một kích thước theo mm, bỏ qua chuỗi a x b x c và số ngoài khoảng hợp lý.
    Nhiều giá trị thì chọn cho thận trọng: giới hạn của vỏ lấy số nhỏ nhất, kích thước linh kiện lấy số lớn nhất."""
    text = fold(clean(value)).replace(",", ".")
    if not text or DIMENSION.search(text):
        return None
    scale = 10 if re.search(r"\d\s*(?:cm\b|centimet)", text) else 1
    sizes = [x for x in (float(x) * scale for x in re.findall(r"\d+(?:\.\d+)?", text)) if low <= x <= high]
    return round(max(sizes) if largest else min(sizes)) if sizes else None


def case_limit(value: object, low: float, high: float, label: str) -> int | None:
    """Giới hạn kích thước của vỏ. Ô ghi về quạt, radiator hay khoảng hở thì bỏ qua.
    Ô bắt đầu bằng một số thì lấy số đó; có nhãn đúng loại thì lấy số sau nhãn; còn lại lấy số hợp lý đầu tiên."""
    text = fold(clean(value)).replace(",", ".")
    first = re.match(r"\s*(?:len (?:den|toi)|up to|max\.?|toi da)?\s*(\d+(?:\.\d+)?)\s*(mm|cm)\b", text)
    if first:
        return limit_mm(first[1] + first[2], low, high)
    if re.search(r"fan|quat|radiator|\brad\b|front|rear|\btop\b|truoc|\bsau\b|\btren\b|clearance|khoang trong|khe ho"
                 r"|\d\s*[x×*]\s*\d|\d\s*-\s*\d", text):
        return None
    labeled = re.search(r"(?:" + label + r")\D{0,25}?(\d+(?:\.\d+)?)\s*(mm|cm)", text)
    if labeled:
        return limit_mm(labeled[1] + labeled[2], low, high)
    scale = 10 if re.search(r"\d\s*(?:cm\b|centimet)", text) else 1
    # Số dính sau chữ là tên mẫu, ví dụ 'h100i'.
    sizes = [x for x in (float(x) * scale for x in re.findall(r"(?<![a-z\d.])\d+(?:\.\d+)?", text)) if low <= x <= high]
    return round(sizes[0]) if sizes else None


def case_cooler_limit(value: object) -> int | None:
    """Chiều cao tản nhiệt CPU tối đa của vỏ. Số không ghi đơn vị phải từ 100 vì hay là tên mẫu hoặc cỡ quạt."""
    low = 60 if re.search(r"\d\s*(?:mm|cm)\b", fold(clean(value))) else 100
    return case_limit(value, low, 220, r"tan nhiet cpu|cpu cooler|cooler")


def cooler_bound(value: object) -> int | None:
    """Cạnh lớn nhất của tản khí, là cận trên của chiều cao dù ghi theo thứ tự nào.
    Bỏ kích thước có dạng quạt (hai cạnh bằng nhau, cạnh còn lại mỏng)."""
    text = fold(clean(value))
    sizes = dimensions(text)
    if not sizes or len(sizes) != 3 or re.search(r"fan|quat", text):
        return None
    a, b, c = sorted(sizes)
    if a <= 40 and c - b <= 5:
        return None
    return round(c) if 30 <= c <= 200 else None


def within(count: int | None, high: int) -> int | None:
    """Số đếm ngoài khoảng hợp lý là lỗi đọc, ví dụ tốc độ RAM 4800 trong ô số khe."""
    return count if count and count <= high else None


def ram_slot_count(value: object) -> int | None:
    """Số khe RAM, ví dụ '4', '4 x DIMM, Max. 128GB' hoặc '2 khe DDR4'. Khe PCIe không tính. Chỉ nhận 2, 4 hoặc 8 khe."""
    text = fold(clean(value))
    match = re.fullmatch(r"([248])(?:\.0)?", text) or re.search(
        r"(?<![\d.])(?<!ddr)([248])\s*\)?\s*(?:x\s*)?(?:o cam\s*)?\(?(?:khe\b(?!\s*(?:cam\s*)?(?:pci|m\.?2))|u?dimm?\b|ddr[345])", text)
    return int(match[1]) if match else None


def ram_modules(value: object) -> int | None:
    """Số thanh RAM, ví dụ '2 thanh'. Không nhầm với 'XMP 2.0' hay '16 triệu màu'."""
    match = re.search(r"(?<![\d.])([1248])(?![\d.])", clean(value))
    return int(match[1]) if match else None


def max_ram_text(value: object) -> int | None:
    """Dung lượng RAM tối đa trong mô tả bộ nhớ, ví dụ 'Max. 64GB' hoặc 'tối đa 2TB'."""
    match = re.search(r"(?:max\.?|maximum[a-z ]{0,20}|toi da|up to|len (?:den|toi))\s*:?\s*(\d{1,4})\s*(gb|tb)\b", fold(clean(value)))
    size = int(match[1]) * (1024 if match[2] == "tb" else 1) if match else None
    return size if size and 4 <= size <= 4096 else None


def sata_count(value: object) -> int | None:
    """Số cổng SATA trong mô tả lưu trữ. Không nhầm với khe M.2 hỗ trợ SATA."""
    match = re.search(r"(?<![\d.])(\d{1,2})\s*(?:x\s*)?(?:cong\s*)?sata", fold(clean(value)))
    return int(match[1]) if match and int(match[1]) <= 12 else None


M2_SLOT = re.compile(r"(?<![\d.])(\d{1,2})\s*(?:[x×]|(?=khe))\s*(?:(?:khe|cam|dau noi|o cam|hyper|blazing|ultra|x)\s*)*m\.?\s?2(?:_(\d))?(?!\d)")
M2_HEADER = re.compile(r"[\s:(,-]*(?:\d{1,2}\s*[x×]\s*)?m\.?\s?2")
KEY_E = re.compile(r"[^,;]{0,30}?(?:\bkey[ -]?e\b|\be[ -]?key\b|\b(?:khoa|phim) e\b|cnvi)")


def m2_count(value: object) -> int | None:
    """Số khe M.2 cho ổ lưu trữ. Mô tả liệt kê từng khe, ví dụ '1x M.2_1 ... 1x M.2_2', thì cộng lại.
    Có câu tổng cộng, hoặc số tổng đứng ngay trước danh sách như '4 x M.2: 1 x M.2 ...', thì lấy số tổng.
    Khe Key E dành cho card Wi-Fi nên không tính."""
    text = fold(clean(value))
    listed, numbered = [], set()
    slots = list(M2_SLOT.finditer(text))
    total = re.search(r"\b(?:total|tong)\b", text) or slots and not slots[0][2] and M2_HEADER.match(text, slots[0].end())
    for match in slots:
        if KEY_E.match(text, match.end()):
            continue
        if match[2]:
            numbered.add(match[2])
        else:
            listed.append(int(match[1]))
    names = len(set(re.findall(r"m\.?\s?2_(\d)", text)))
    count = max([names, *listed]) if total else max(names, sum(listed) + len(numbered))
    return within(count, 12)


def m2_column(value: object) -> int | None:
    """Cột số khe M.2 của dữ liệu cũ, dạng '2.0' hoặc '2 khe'. Thường chỉ đếm khe đầu tiên nên chỉ dùng khi không có mô tả."""
    match = re.match(r"(\d{1,2})(?:\.0)?\s*(?:khe\b|$)", fold(clean(value)))
    return within(int(match[1]), 8) if match else None


def gpu_length(value: object) -> int | None:
    """Chiều dài card là cạnh dài nhất."""
    sizes = dimensions(value)
    if sizes is None:
        return limit_mm(value, 120, 420, largest=True)
    return round(max(sizes)) if 120 <= max(sizes) <= 420 else None


def psu_size(value: object) -> tuple[str | None, int | None]:
    """Chuẩn và chiều dài bộ nguồn. ATX có mặt cắt 150 x 86 mm, SFX 125 x 63,5 mm.
    Có nhiều kích thước cùng chuẩn thì lấy chiều dài lớn nhất cho thận trọng."""
    found = []
    for sizes in all_dimensions(value):
        for kind, width, height in (("ATX", 150, 86), ("SFX", 125, 63.5)) if len(sizes) == 3 else ():
            rest = list(sizes)
            for target in (width, height):
                near = min(rest, key=lambda x: abs(x - target))
                if abs(near - target) > 2:
                    break
                rest.remove(near)
            else:
                found.append((kind, rest[0]))
                break
    if not found:
        return None, None
    lengths = [length for kind, length in found if kind == found[0][0]]
    return found[0][0], round(max(lengths)) if 90 <= max(lengths) <= 260 else None


RADIATORS = (420, 360, 280, 240, 140, 120)


def radiator_size(name: str, value: object) -> int | None:
    """Cỡ radiator theo quạt (120 đến 420 mm). Cửa hàng thường ghi chiều dài cả khung, ví dụ 394 mm cho cỡ 360."""
    match = re.search(r"(?<!\d)(420|360|280|240|140|120)(?!\d)", name)
    length = int(match[1]) if match else number(value) or 0
    return next((size for size in RADIATORS if size <= length <= 480), None)


def cooler_height(value: object) -> int | None:
    """Chiều cao tản khí từ nhãn H/cao, hoặc số thứ ba khi chuỗi ghi thứ tự dài x rộng x cao."""
    text = fold(clean(value)).replace(",", ".")
    scale = 10 if re.search(r"\d\s*(?:cm\b|centimet)", text) else 1
    labeled = re.search(r"(\d+(?:\.\d+)?)\s*(?:mm|cm)?\s*\(\s*(?:h|c|cao)\s*\)|\b(?:h|cao)\s*[:=]?\s*(\d+(?:\.\d+)?)", text)
    if labeled:
        height = float(labeled[1] or labeled[2]) * scale
    elif re.search(r"l\s*[x×]\s*w\s*[x×]\s*h|dai\s*[x×]\s*rong\s*[x×]\s*cao", text) and (sizes := dimensions(text)) and len(sizes) == 3:
        height = sizes[2]
    else:
        return None
    return round(height) if 30 <= height <= 200 else None


def psu_watts(name: str, value: object) -> int | None:
    """Công suất nguồn: số kèm W trong tên, rồi trong ô thông số, cuối cùng là số tròn trong tên như 'RM850e'.
    Ô ghi 'dưới 500W' chỉ là cận nên bỏ qua. Số trong tên dưới 500 cũng bỏ, vì nguồn rẻ hay ghi tên cao hơn công suất thật."""
    title = fold(name)
    found = (re.findall(r"(?<!\d)(\d{3,4})\s*w\b", title) + re.findall(r"(?<![<\d])(?<!< )(?<!duoi )(\d{3,4})\s*w\b", fold(clean(value)))
             + [x for x in re.findall(r"(?<![\d.])(\d{3,4})(?![\d.])", title) if int(x) >= 500 and int(x) % 50 == 0])
    return next((int(x) for x in found if 200 <= int(x) <= 3000), None)


def pcie_connectors(value: object) -> str | None:
    """Đầu cấp nguồn PCIe cho GPU của bộ nguồn, ví dụ '4 x 8-pin + 1 x 16-pin'. Bỏ đầu CPU/EPS."""
    text = fold(clean(value).replace("\u200e", "")).upper().replace("×", "X").replace("*", " X ")
    text = re.sub(r"(CHAN|PIN)(?=\d)", r"\1|", text)
    text = re.sub(r"\bCHAN\b", "PIN", text)
    text = re.sub(r"\s*\+\s*", "+", text)
    text = re.sub(r"12V[\s-]*2\s*X\s*6", "12VHPWR", text)
    text = re.sub(r"PCI\s+EXPRESS|PCI[\s-]*E\b|PCI[\s-]*EXPRESS", "PCIE", text)
    labels = r"MB|ATX|CPU|EPS|PCIE|SATA|MOLEX|PERIPH|NGOAI VI|FDD|FLOPPY|\d+\+\d+|\d+[\s-]*PIN"
    text = re.sub(r"((?<![A-Z])X\s*\d+)\s+(?=(?:" + labels + r"))", r"\1|", text)
    text = re.sub(r"(?<=\S)(?<!PCIE)(?<!VGA)\s+(?=\d+\s*X\s*(?:\d|PCIE|VGA|CPU|EPS|SATA|MOLEX|ATX|MB))", "|", text)
    text = re.sub(r"(:\s*\d+)\s+(?!X\b)", r"\1|", text)
    found = {}
    for item in re.split(r"[,;|]|/(?=\s)|(?<=\s)/|\s-\s", text):
        if not re.search(r"PCIE|VGA|GPU|6\+2|12\+4|12VHPWR|16[\s-]*PIN|6[\s-]*PIN\+2", item):
            continue
        if re.search(r"CPU|EPS|ATX\s*12V|4\+4|\bMB\b|MAIN|24[\s-]*PIN|20\+4", item) and not re.search(r"PCIE|VGA|6\+2|12\+4|12VHPWR", item):
            continue
        kind = ("16" if re.search(r"12\+4|12VHPWR|\b1[26][\s-]*PIN", item) else
                "8" if re.search(r"6\+2|6[\s-]*PIN\+2|\b8[\s-]*PIN|\b8\s*\(|\b8/6|\b6/8", item) else "6" if re.search(r"\b6[\s-]*PIN", item) else None)
        count = (re.search(r"(?<![\d.])(\d+)\s*X\s*(?=\d|[A-Z])", item) or re.search(r"(?<![A-Z])X\s*(\d+)", item)
                 or re.match(r"\s*(\d+)\s+(?=PCIE|VGA|CAP\b|DAU\b|DAY\b)", item) or re.search(r":\s*(\d+)\s*$", item))
        if not kind or not count or not 0 < int(count[1]) <= 12:
            return None
        found[kind] = found.get(kind, 0) + int(count[1])
    return " + ".join(f"{n} x {k}-pin" for k, n in sorted(found.items(), key=lambda kv: -int(kv[0]))) or None


def sockets(value: str) -> list[str]:
    pattern = r"(?<![A-Z0-9])(?:(?:FCLGA|LGA|SOCKET)[\s:-]*)([0-9]{4}(?:-[13])?)\b|(?<![A-Z0-9])(?:AMD[\s-]*)?(AM[345]\+?|TR4|STRX4|STR5|SP3|SP5|FM2\+?)(?![A-Z0-9])"
    return sorted({("LGA" + m[1]) if m[1] else m[2] for m in re.finditer(pattern, value.upper())})


def cooler_sockets(value: str) -> set[str]:
    """Socket trong ô danh sách của tản nhiệt, nơi 'LGA' chỉ ghi một lần, ví dụ 'LGA 1851 / 1700 / 1200 / 115x'."""
    text = value.upper().replace("17XX", "1700").replace("115X", "1150/1151/1155/1156")
    return {"LGA" + x for x in re.findall(r"(?<!\d)(1851|1700|1200|115[0156]|1366|2011|2066)(?![\d-])", text)}


def cpu_socket(name: str) -> str | None:
    """Socket theo mã CPU, vì cửa hàng có khi bỏ trống hoặc ghi sai. Dòng X của Intel và Threadripper dùng socket khác nên để trống."""
    title = fold(name)
    if title_category(name) != "cpu":
        return None
    found = {"LGA1851" for _ in re.findall(r"\bultra [3579][ -]*2\d\d(?!\d)", title)}
    for digits, suffix in re.findall(r"\bi[3579][ -]*(\d{4,5})([a-z]*)", title):
        generation = int(digits[:-3])
        if not suffix.startswith("x") and digits not in {"6800", "6850", "6900"}:
            found.add("LGA1151" if 6 <= generation <= 9 else "LGA1200" if generation in {10, 11} else "LGA1700" if 12 <= generation <= 14 else None)
    for series in re.findall(r"\bryzen (?:pro )?[3579][ -]*(?:pro )?([1-57-9])\d{3}", title):
        found.add("AM4" if int(series) <= 5 else "AM5")
    return found.pop() if len(found) == 1 else None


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
                         r"phu kien|day nguon|bo dung|card mo rong|bo chia|adapter|hop o cung|dich vu|bao hanh|"
                         r"may (?:bo|tram|chu|pos|ban hang|tinh tram|choi game)|server|apple|microsoft surface|"
                         r"gia treo|chai ve sinh|bo cap nguon|cable|sua chua|tai nghe|ban phim|buong lai|block nuoc|"
                         r"qua tang|fan(?! cpu)|quat (?:thung|may|sama|corsair)|quat/ fan|bo \d quat|bo den)\b",title))


def spec_fields(category: str, name: str, row: dict, url: str) -> dict:
    try:
        raw = json.loads(row.get("specifications") or "{}")
    except (TypeError, ValueError):
        raw = {}
    raw = raw if isinstance(raw, dict) else {}
    normalized = {fold(clean(key).rsplit(">", 1)[-1]).strip(): clean(val) for key, val in raw.items()}

    def field(*keys: str) -> str:
        return next((x for k in keys if (x := clean(row.get(k)) or normalized.get(fold(k), ""))), "")

    def parsed(parse, *keys: str):
        """Giá trị đọc được đầu tiên. Một ô ghi sai không che mất ô đúng ở khóa sau."""
        return next((x for k in keys if (x := parse(field(k))) is not None), None)

    text = name + " " + url.rsplit("/", 1)[-1]
    explicit_socket = sockets(field("socket", "CPU Socket", "Socket CPU", "sockets supported"))
    title_socket = sockets(text)
    socket = (title_socket or explicit_socket)
    socket = socket[0] if len(socket) == 1 else None
    if title_socket and explicit_socket and title_socket != explicit_socket:
        socket = None
    if category == "cpu":
        socket = cpu_socket(name) or socket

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

    forms = lambda value: sorted({m.replace("MICRO-ATX", "MATX").replace("MICRO ATX", "MATX").replace("MINI ITX", "MINI-ITX") for m in re.findall(r"(?<![A-Z])(?:MICRO[- ]ATX|MINI[- ]ITX|M-?ATX|E-?ATX|ATX|ITX)(?![A-Z])", value.upper().replace("I-ATX", "ITX"))})
    form = forms(field("form_factor", "kích thước bo mạch", "form factor", "kích cỡ")) or forms(name)
    supported = forms(field("supported_mainboards", "Mainboard hỗ trợ", "Hỗ trợ bo mạch chủ", "Motherboard Support", "Hỗ trợ mainboard"))
    core_field = field("Số nhân", "Số lõi", "Lõi bộ xử lý (P+E) 17")
    core_title = re.search(r"\b(\d{1,2})\s*(?:nhân|cores?(?!\s*(?:i\d|ultra))|c)\b",name,re.I)
    # Tên ghi tổng số nhân. Ô thông số có khi chỉ ghi số nhân hiệu năng cao.
    cores = int(core_title[1]) if core_title else number(core_field)
    interface_text = field("interface", "Chuẩn giao tiếp", "Giao tiếp", "form_factor") + " " + name
    interface = "nvme" if re.search(r"\bNVMe\b|\bPCIe\b",interface_text,re.I) else "sata" if re.search(r"\bSATA(?:3|III)?\b",interface_text,re.I) else None
    # Tên ghi '2x16GB' hoặc '16GBx2'.
    kits = (re.findall(r"\b([1248])\s*[x×*]\s*(\d+)\s*GB", name, re.I)
            or [(count, size) for size, count in re.findall(r"\b(\d+)\s*GB\s*[x×*]\s*([1248])\b", name, re.I)])
    ram_kit = [int(x) for x in kits[0]] if kits else None
    gpu_memory = field("vram_capacity","Dung lượng bộ nhớ","Bộ nhớ")
    title_memory = re.search(r"\b(\d{1,3})\s*(?:GB\b|G(?=\b|D[34567]))",name,re.I)
    vram = int(title_memory[1]) if title_memory else capacity(gpu_memory) or (number(gpu_memory) if gpu_memory.isdigit() else None)
    vram = vram if vram and vram<=192 else None
    cooler_type = field("cooler_type","Loại tản nhiệt")
    liquid = bool(re.search(r"\baio\b|tan nuoc|liquid|water",fold(name+" "+cooler_type)))
    radiator = radiator_size(name, field("radiator_size","Kích thước radiator")) if liquid else None
    psu_forms = lambda value: sorted(set(re.findall(r"\b(?:SFX-L|SFX|TFX|ATX)\b",value.upper())))
    psu_type = psu_forms(field("form_factor","Kiểu nguồn","Chuẩn nguồn") or name)
    psu_dims = ("form_factor","Kích thước","Kích thước nguồn","KÍCH THƯỚC (DXWXH)","Kích thước (D x R x C)","Kích thước (CxRxD)",
                "Kích thước ( W / H / D )","Size quy chuẩn (Dimensions)","Kích thước sản phẩm","- Kích thước")
    psu_shape, psu_length = parsed(lambda v: (lambda s: s if s[0] else None)(psu_size(v)), *psu_dims) or (None, None)
    if not psu_type and psu_shape:
        psu_type = [psu_shape]
    psu_pcie = parsed(pcie_connectors,"Số cổng cắm","Kết nối","CỔNG KẾT NỐI","Cáp kết nối","Cổng kết nối","Số lượng cable kết nối",
                      "Đầu cấp điện cho hệ thống","Đầu kết nối","Đầu nối PCIe","PCIe Connectors","Đầu cấp nguồn VGA",
                      "Đầu kết nối PCI-E 6+2 pin","PCI-E (6 + 2 PIN)")
    pcie_count = field("Đầu kết nối PCI-E 6+2 pin","PCI-E (6 + 2 PIN)")
    if not psu_pcie and re.fullmatch(r"\d{1,2}", pcie_count) and 0 < int(pcie_count) <= 12:
        psu_pcie = f"{int(pcie_count)} x 8-pin"
    air_height = None if liquid else (parsed(lambda v: limit_mm(v, 30, 200, largest=True), "Chiều cao tản nhiệt","Cooler Height","Chiều cao",
                                             "Chiều cao - tản nhiệt khí CPU")
                                      or parsed(cooler_height, "Overall Dimension","Kích thước","Dimensions"))
    height_cm = field("Chiều cao (cm)")
    if not liquid and not air_height and re.fullmatch(r"\d{1,2}(?:[.,]\d+)?", height_cm) and 30 <= float(height_cm.replace(",", ".")) * 10 <= 200:
        air_height = round(float(height_cm.replace(",", ".")) * 10)
    memory_keys = ("RAM hỗ trợ","Hỗ trợ RAM","Bộ nhớ","Khe cắm RAM","Khe RAM tối đa","Memory","Bộ nhớ trong","RAM")
    storage_keys = ("Lưu trữ","Khe cắm ổ cứng","Storage","Bộ lưu trữ","Khe cắm trong","Lưu trữ mở rộng")
    m2_keys = (*storage_keys,"Ổ cứng hỗ trợ","Hỗ trợ ổ cứng","Giao diện lưu trữ","Cổng kết nối bên trong","Cổng kết nối (Internal)",
               "Cổng kết nối ( I/O bên trong)","Cổng kết nối (I/O bên trong)","Cổng kết nối I/O bên trong","Kết nối I/O bên trong","m2_slots","Số khe M.2")
    max_ram = field("max_ram_gb","Dung lượng RAM tối đa","Hỗ trợ bộ nhớ tối đa")
    air_bound = None if liquid or air_height else parsed(cooler_bound, "Overall Dimension","Kích thước","Dimensions","Kích thước tản nhiệt",
                                                          "Kích thước sản phẩm","Kích thước Radiator (cm)","radiator_size")
    wireless = fold(field("wifi_bluetooth","Kết nối không dây","Wi-Fi / Bluetooth") + " " + name)
    case_type = fold(field("case_type","Loại vỏ","Kiểu case","Loại case","Case Form Factor") + " " + name)
    enclosure = next((key for key,pattern in {"sff":r"\bsff\b|\bsmall form factor\b","mini":r"\bmini[ -]+tower\b",
                     "mid":r"\bmid[ -]+tower\b","full":r"\bfull[ -]+tower\b"}.items() if re.search(pattern,case_type)),None)
    socket_list = field("socket_support","Socket hỗ trợ","CPU Socket Support")
    shared = {"socket": socket, "ddr": ddr}
    specs = {
        "cpu": {**shared, "cores": cores, "tdp_w": number(field("tdp_watt", "TDP", "Công suất cơ bản của bộ xử lý (W)")), "igpu": field("igpu", "Đồ họa tích hợp") or None},
        "gpu": {"vram_gb": vram, "tdp_w": number(field("tdp_watt","TDP","Công suất tiêu thụ")), "length_mm": parsed(gpu_length,"length_mm","Chiều dài card","Card length","Kích thước card","Kích thước"), "power_connectors": field("power_connectors","Đầu cấp nguồn","Power Connectors") or None},
        "mainboard": {**shared, "chipset": chipset or None, "form_factor": form[0] if len(form)==1 else None, "ram_slots": parsed(ram_slot_count,"ram_slots","Số khe RAM",*memory_keys,"Khe cắm bộ nhớ"),
                      "max_ram_gb": capacity(max_ram) or number(max_ram) or parsed(max_ram_text,*memory_keys),
                      "m2_slots": parsed(m2_count,*m2_keys) or parsed(m2_column,"m2_slots","Số khe M.2"),
                      "sata_ports": within(number(field("sata_ports","Số cổng SATA")),12) or parsed(sata_count,*storage_keys), "wifi": True if re.search(r"\bwi[ -]?fi\b",wireless) and not re.search(r"\bkhong (?:co )?wi[ -]?fi\b",wireless) else None,
                      "bluetooth":True if re.search(r"\bbluetooth\s*[3456](?:\.\d)?\b",wireless) else None},
        "ram": {"ddr": ddr, "capacity_gb": ram_kit[0]*ram_kit[1] if ram_kit else capacity(name) or capacity(field("capacity","Dung lượng")), "modules": ram_kit[0] if ram_kit else ram_modules(field("kit_type")), "form_factor": "SODIMM" if re.search(r"SO[- ]?DIMM|laptop",name,re.I) else "DIMM" if re.search(r"\bdesktop\b|\bUDIMM\b",name,re.I) else None},
        "psu": {"wattage": psu_watts(name, field("wattage", "Công suất", "Output Power")), "form_factor": psu_type[0] if len(psu_type)==1 else None,
                "length_mm": parsed(lambda v: limit_mm(v, 90, 260, largest=True),"PSU Length","Chiều dài bộ nguồn") or psu_length, "efficiency": field("efficiency_rating","Hiệu suất") or None,
                "gpu_connectors": psu_pcie},
        "case": {"supported_form_factors": supported or None,
                 "gpu_max_mm": parsed(lambda v: case_limit(v, 150, 500, r"vga|gpu|card"),"gpu_length_max","Chiều dài VGA tối đa","Max GPU Length","Độ dài GPU tối đa","Chiều dài card đồ họa tối đa","Hỗ trợ VGA dài tối đa"),
                 "cooler_max_mm": parsed(case_cooler_limit,"Chiều cao bộ làm mát CPU tối đa","cpu_cooler_height_max","Chiều cao tản nhiệt CPU tối đa","Chiều cao tối đa tản nhiệt CPU","Hỗ trợ tản nhiệt CPU cao"),
                 "radiator_support": field("radiator_support","Hỗ trợ radiator","Kích thước radiator tối đa","Radiator Support") or None,
                 "psu_max_mm": parsed(lambda v: case_limit(v, 120, 300, r"psu|nguon|power supply"),"psu_length_max","Chiều dài PSU tối đa","Độ dài PSU tối đa"), "psu_forms":psu_forms(field("PSU Form Factors","Hỗ trợ loại nguồn","Chuẩn nguồn hỗ trợ")) or None,
                 "case_size":enclosure},
        "cooler": {"sockets": sorted({*sockets(socket_list + " " + name), *cooler_sockets(socket_list)}) or None, "height_mm": air_height, "height_max_mm": air_bound, "radiator_mm": radiator, "type": cooler_type or ("Tản nước" if liquid else None)},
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
        if observed_at and observed_at.tzinfo:
            observed_at = observed_at.astimezone().replace(tzinfo=None)
    except (ValueError, OSError, OverflowError):
        observed_at = None
    if observed_at and observed_at > datetime.now():
        return None, "future_date"
    return {"name": name[:500], "url": url, "url_key": digest(source + "|" + url), "source": source,
            "category": kind, "match_key": digest(kind + "|" + name.casefold()), "brand": brand,
            "model": parsed["model"][:160] or None, "sku": clean(raw.get("sku") or raw.get("product_code") or extra.get("sku"))[:120] or None,
            "image_url": safe_url(raw.get("image_url") or "") or None, "specs": parsed["specs"],
            "price": price, "list_price": listed, "stock": stock, "observed_at": observed_at}, None
