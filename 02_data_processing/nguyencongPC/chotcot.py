"""
extract_fallback v2 — Drop-in replacement cho hàm cùng tên trong pipeline.

THAY ĐỔI SO VỚI v1:
  - Thêm norm_text (ASCII, no-accent) để matching dễ hơn, tránh sai sót Unicode
  - CPU:      igpu  — regex bắt "UHD 730", "Radeon Vega 11", "Iris Xe Graphics"
  - RAM:      ram_height — parse từ chuỗi kích thước đa dạng format
  - SSD:      tbw   — extract số TB từ mọi biến thể "120tb", "380tbw", "200TBW"
              nand_type — bắt 3D TLC/QLC/MLC/V-NAND/VNAND/3D NAND
  - Nguon:    modularity — mở rộng patterns, thêm "day roi", "day cap"
              pcie_5_support — bổ sung 12V-2x6, PCIe 5.1, "16 pin", "12+4 pin"
              protection_features — extract toàn bộ mã bảo vệ (OVP/OCP/SCP…)
  - Vo_Case:  psu_position — chuẩn hóa đầy đủ 4 giá trị (Bottom/Top/Side/Front)
              radiator_support — detect AIO size từ context
  - Tan_Nhiet:tdp_rating — bắt "W" / "Watt" trong context tản nhiệt
  - Man_Hinh: refresh_rate — 60/75/100/144/165/240/360 Hz
              panel_type  — IPS/VA/TN/OLED/Nano-IPS/QLED/Mini-LED
              response_time — "1ms GTG", "4ms"
              hdr_support   — HDR400/HDR600/HDR1000/True HDR/Dolby Vision
"""

import re
import unicodedata


# ---------------------------------------------------------------------------
# Tái sử dụng helper từ pipeline gốc
# ---------------------------------------------------------------------------
def _normalize_key(text: str) -> str:
    """ASCII-lowercase, strip accents, đ→d, separators→space."""
    if not isinstance(text, str):
        return ""
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    cleaned = re.sub(r"[_\-\./\\]", " ", stripped.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


# ---------------------------------------------------------------------------
# Helpers nội bộ
# ---------------------------------------------------------------------------
def _find_igpu_name(text: str, norm: str) -> str | None:
    """
    Trích tên iGPU từ product_name + All_Specs.
    Ưu tiên tên đầy đủ hơn chỉ keyword.
    """
    # Pattern 1: "Intel UHD Graphics 770 / 730 / 630"
    m = re.search(
        r"\b(Intel\s+(?:UHD|HD|Iris\s+Xe?)\s+Graphics(?:\s+\d+)?)",
        text, re.I
    )
    if m:
        return m.group(1).strip()

    # Pattern 2: "Iris Xe Graphics" / "Iris Pro"
    m = re.search(r"\b(Iris\s+(?:Xe\s*)?(?:Pro\s*)?Graphics(?:\s+\d+)?)", text, re.I)
    if m:
        return m.group(1).strip()

    # Pattern 3: "Radeon Graphics" / "Radeon Vega N" / "Radeon™ Graphics"
    m = re.search(r"\b(Radeon\s+(?:™\s*)?(?:Vega\s+\d+|RX\s*\d+|Graphics))", text, re.I)
    if m:
        return m.group(1).strip()

    # Pattern 4: Normalized fallback — "uhd 730", "uhd graphics 770"
    m = re.search(r"\b((?:intel\s+)?uhd\s+(?:graphics\s+)?(\d{3,4}))", norm, re.I)
    if m:
        return "Intel UHD Graphics " + m.group(2)

    # Pattern 5: AMD iGPU từ norm — "radeon vega 11", "do hoa radeon"
    m = re.search(r"radeon\s+(?:vega\s*)?(\d+)", norm, re.I)
    if m:
        return "AMD Radeon Graphics " + m.group(1)

    # Pattern 6: CPU không có iGPU (F-series Intel, Ryzen non-G)
    # Không trả None mà trả "Không có" giúp fill_rate tăng
    if re.search(r"\bi[39]-\d{4,5}[Ff]\b|\bRyzen\s+\d+\s+\d{4}[^GgXx]", text, re.I):
        return "Không có"

    return None


def _parse_ram_height(text: str, norm: str) -> str | None:
    """
    Trích chiều cao (height) của RAM module từ chuỗi kích thước đa dạng.

    Các format gặp trong data:
      "133.35 x 40 x 8 mm"           → 8mm  (dim thứ 3 = W/H nhỏ nhất)
      "138.95(l) x 42.5(w) x 8.2(h)" → 8.2mm (nhãn h)
      "32(h) x 134(l) mm"             → 32mm (nhãn h ở đầu)
      "height: 42 mm / 1.73 inch"     → 42mm
      "44 mm / 1.73 inch"             → 44mm (standalone sau keyword height)
      "(hxlxw): 46.1 x 144.2 x 7 mm" → 46.1mm (h đứng đầu)
      "chiều cao: 34.8 mm"            → 34.8mm
      "form factor/pcb height: 1.23 inch" → bỏ qua (quá nhỏ, là PCB thickness)
    """
    # Ưu tiên 1: chiều cao / height sau dấu :
    m = re.search(
        r"(?:chieu\s*cao|height)\s*[:/]\s*([\d\.]+)\s*(?:mm|inch)",
        norm, re.I
    )
    if m:
        val = float(m.group(1))
        unit = "mm" if "mm" in norm[m.start(): m.end()+5] else "inch"
        if unit == "inch":
            val = round(val * 25.4, 1)
        if 20 <= val <= 60:          # khoảng hợp lệ cho RAM height
            return f"{val:.1f}mm".rstrip("0").rstrip(".")

    # Ưu tiên 2: nhãn (h) tường minh — "42.5(w) x 8.2(h)"  hoặc  "32(h) x 134(l)"
    m = re.search(r"([\d\.]+)\s*\(h\)", norm, re.I)
    if m:
        val = float(m.group(1))
        if 20 <= val <= 60:
            return f"{val:.1f}mm".rstrip("0").rstrip(".")

    # Ưu tiên 3: format "(hxlxw): N x ..." — h là số đầu tiên
    m = re.search(r"\(h\s*[x×*]\s*l\s*[x×*]\s*w\)[^\d]*([\d\.]+)", norm, re.I)
    if m:
        val = float(m.group(1))
        if 20 <= val <= 60:
            return f"{val:.1f}mm".rstrip("0").rstrip(".")

    # Ưu tiên 4: "N mm" standalone sau keyword height/cao (dạng "44 mm / 1.73 inch")
    # Chỉ áp dụng khi đoạn text có keyword liên quan
    if re.search(r"height|chieu\s*cao|h\s*[=:]", norm, re.I):
        m = re.search(r"\b([\d\.]+)\s*mm\b", norm)
        if m:
            val = float(m.group(1))
            if 25 <= val <= 60:
                return f"{val:.1f}mm".rstrip("0").rstrip(".")

    # Ưu tiên 5: kích thước 3 chiều "L x W x H" → lấy chiều nhỏ nhất ≥ 25mm
    # QUAN TRỌNG: dùng raw text, không dùng norm vì _normalize_key đổi "." → " "
    # khiến "133.35" thành "133 35" và regex bắt sai chiều.
    # Heuristic: RAM height thường 25–50mm, length ~133mm, width ~8mm
    dims = re.findall(r"([\d\.]+)\s*[x×*]\s*([\d\.]+)\s*[x×*]\s*([\d\.]+)", text)
    for d in dims:
        vals = sorted([float(x) for x in d])
        # Loại outlier: length ~133mm >> height >> width/thickness
        # Height là dim giữa (sau khi sort): thường 28–50mm
        mid = vals[1]
        if 25 <= mid <= 55 and vals[2] >= 100:   # dim lớn nhất phải là length
            return f"{mid:.1f}mm".rstrip("0").rstrip(".")

    return None


def _parse_tbw(text: str, norm: str) -> str | None:
    """
    Trích TBW (Terabytes Written) từ mọi format:
      "120tb", "380tbw", "600 TBW", "1200tb", "tbw: 200tb", "tbw: 100" (bare number)
    Trả về chuỗi chuẩn "NTB" (làm tròn).
    """
    # Có đơn vị tb / tbw rõ ràng
    m = re.search(r"\b(\d{2,6})\s*tbw?\b", norm, re.I)
    if m:
        return m.group(1) + "TB"

    # Bare number sau "tbw:"
    m = re.search(r"tbw\s*[:/]\s*(\d{2,6})\b", norm, re.I)
    if m:
        return m.group(1) + "TB"

    # "X terabytes written"
    m = re.search(r"(\d{2,6})\s*terabytes?\s*written", norm, re.I)
    if m:
        return m.group(1) + "TB"

    return None


def _parse_nand_type(text: str, norm: str) -> str | None:
    """Trích loại NAND: 3D TLC / 3D QLC / 3D MLC / V-NAND / SLC."""
    # V-NAND Samsung
    if re.search(r"v[\s\-]?nand", norm, re.I):
        tier = re.search(r"v[\s\-]?nand\s*(tlc|qlc|mlc|slc)", norm, re.I)
        return "V-NAND " + tier.group(1).upper() if tier else "V-NAND"

    # 3D NAND / 3D TLC / 3D QLC
    m = re.search(r"3d\s+(?:nand\s*)?(tlc|qlc|mlc|slc)", norm, re.I)
    if m:
        return "3D " + m.group(1).upper()

    # Bare TLC/QLC/MLC/SLC
    m = re.search(r"\b(tlc|qlc|mlc|slc)\b", norm, re.I)
    if m:
        return m.group(1).upper()

    # "3D NAND" không rõ tier
    if re.search(r"\b3d\s+nand\b", norm, re.I):
        return "3D NAND"

    return None


def _parse_protection_features(text: str, norm: str) -> str | None:
    """
    Gom tất cả mã bảo vệ PSU (OVP, OCP, SCP, UVP, OPP, OTP, NLO, SIP…).
    Trả về chuỗi liệt kê chuẩn: "OVP / OCP / SCP / UVP / OPP / OTP"
    """
    PROT_CODES = ["OVP", "OCP", "SCP", "UVP", "OPP", "OTP", "NLO", "SIP", "LVP", "SPD"]
    found = [c for c in PROT_CODES if re.search(r"\b" + c + r"\b", text, re.I)]
    if len(found) >= 2:
        return " / ".join(found)
    return None


# ---------------------------------------------------------------------------
# MAIN FALLBACK FUNCTION (drop-in replacement)
# ---------------------------------------------------------------------------
def extract_fallback(text: str, component_type: str) -> dict:
    """
    Tầng 2: Regex fallback quét product_name + toàn bộ spec string.
    Chỉ được gọi khi Tầng 1 (mapping) trả về NaN.
    Trả về dict {field_name: extracted_value}.
    """
    extra: dict[str, str] = {}
    if not text:
        return extra

    # norm_text: ASCII lowercase không dấu — dùng để matching an toàn hơn
    norm = _normalize_key(text)

    # ═══════════════════════════════════════════════════════════════════════
    # CPU
    # ═══════════════════════════════════════════════════════════════════════
    if component_type == "CPU":
        # ── cache ────────────────────────────────────────────────────────
        cache_m = re.search(
            r"(\d+)\s*MB\s*(?:Cache|Smart\s*Cache|L[23]|bo\s*nho\s*dem)",
            text, re.I
        )
        if not cache_m:
            cache_m = re.search(
                r"(?:Cache|L3|bo\s*nho\s*dem)\s*[:/]?\s*(\d+)\s*MB",
                text, re.I
            )
        if cache_m:
            extra["cache"] = cache_m.group(1) + "MB"

        # ── base_boost_clock ──────────────────────────────────────────────
        clock_m = re.findall(r"([\d\.]+)\s*GHz", text, re.I)
        if clock_m:
            clocks = sorted(set(clock_m), key=float)
            if len(clocks) == 1:
                extra["base_boost_clock"] = clocks[0] + "GHz"
            elif len(clocks) >= 2:
                extra["base_boost_clock"] = f"{clocks[0]}GHz / {clocks[-1]}GHz"

        # ── max_ram_speed ─────────────────────────────────────────────────
        ram_spd = re.search(r"\b(DDR[45][\s\-]?\d{3,5})\b", text, re.I)
        if ram_spd:
            extra["max_ram_speed"] = ram_spd.group(1).upper().replace(" ", "-")

        # ── igpu ──────────────────────────────────────────────────────────
        # FIX: Tầng 1 mapping chỉ bắt key "do hoa"/"igpu" trong All_Specs.
        # Tầng 2 cần vét thêm:
        #   • Tên iGPU trong product_name: "Core i5-13400 (có UHD 730)"
        #   • Giá trị đã được concat vào full_text từ All_Specs
        #   • CPU không có iGPU (F-series) → "Không có" để tránh NaN
        igpu_val = _find_igpu_name(text, norm)
        if igpu_val:
            extra["igpu"] = igpu_val

        # ── tdp_watt ──────────────────────────────────────────────────────
        tdp_m = re.search(r"\b(TDP|PBP|MTP)\s*[:/]?\s*(\d{2,3})\s*W\b", text, re.I)
        if not tdp_m:
            tdp_m = re.search(r"\b(\d{2,3})\s*W\b(?!\s*(?:DDR|MHz|GHz))", text, re.I)
        if tdp_m:
            w = tdp_m.group(2) if tdp_m.lastindex == 2 else tdp_m.group(1)
            extra["tdp_watt"] = w + "W"

    # ═══════════════════════════════════════════════════════════════════════
    # Mainboard
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "Mainboard":
        # ── ram_slots ─────────────────────────────────────────────────────
        ram_slot = re.search(
            r"\b([2-8])\s*[xX×]\s*(?:DIMM|DDR\d|slot|khe\s*c[aắ]m)",
            text, re.I
        )
        if ram_slot:
            extra["ram_slots"] = ram_slot.group(1)

        # ── m2_slots ──────────────────────────────────────────────────────
        # FIX: Bắt đa dạng hơn: "2 x M.2", "3xM.2", "2 khe M.2"
        m2_slot = re.search(
            r"\b(\d)\s*[xX×]?\s*(?:khe\s*)?M[\.\s]?2\b",
            text, re.I
        )
        if m2_slot:
            extra["m2_slots"] = m2_slot.group(1)

        # ── socket ────────────────────────────────────────────────────────
        socket_m = re.search(
            r"\b(LGA\s*\d{3,4}|AM[45]\b|TR4\b|sTRX4\b|FCLGA\s*\d+)",
            text, re.I
        )
        if socket_m:
            extra["socket"] = socket_m.group(1).upper().replace(" ", "")

        # ── form_factor ───────────────────────────────────────────────────
        if re.search(r"\bMini[\s\-]?ITX\b", text, re.I):
            extra["form_factor"] = "Mini-ITX"
        elif re.search(r"\bM[\.\-]?ATX\b|\bMicro[\s\-]?ATX\b", text, re.I):
            extra["form_factor"] = "Micro-ATX"
        elif re.search(r"\bE[\.\-]?ATX\b|\bExtended[\s\-]?ATX\b", text, re.I):
            extra["form_factor"] = "E-ATX"
        elif re.search(r"\bATX\b", text, re.I):
            extra.setdefault("form_factor", "ATX")

        # ── pcie_version ──────────────────────────────────────────────────
        # FIX: Bắt "Gen 5 x16", "PCIe 5.0 x16", "gen 4" trong product_name
        pcie_m = re.search(
            r"PCIe\s*(?:Gen\s*)?([\d\.]+)\s*[xX]\s*(\d+)",
            text, re.I
        )
        if not pcie_m:
            pcie_m = re.search(r"PCIe\s*([\d\.]+)|Gen\s*([45])\s*x(\d+)", text, re.I)
        if pcie_m:
            if pcie_m.lastindex and pcie_m.lastindex >= 2 and pcie_m.group(2):
                extra["pcie_version"] = f"PCIe {pcie_m.group(1)} x{pcie_m.group(2)}"
            elif pcie_m.group(1):
                extra["pcie_version"] = f"PCIe {pcie_m.group(1)}"

    # ═══════════════════════════════════════════════════════════════════════
    # VGA
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "VGA":
        # ── vram_capacity ─────────────────────────────────────────────────
        vram = re.search(r"\b(\d{1,2})\s*GB\b", text, re.I)
        if vram:
            extra["vram_capacity"] = vram.group(1) + "GB"

        # ── vram_type ─────────────────────────────────────────────────────
        vtype = re.search(r"\b(GDDR\d+X?|GDDR\d+|HBM\d*|LPDDR\d+)\b", text, re.I)
        if vtype:
            extra["vram_type"] = vtype.group(1).upper()

        # ── bus_width ─────────────────────────────────────────────────────
        bus = re.search(
            r"\b(64|96|128|160|192|256|320|384|512)[\s\-]?bit\b",
            text, re.I
        )
        if bus:
            extra["bus_width"] = bus.group(1) + "-bit"

        # ── pcie_version ──────────────────────────────────────────────────
        # FIX: Không có gì trong product_name; quét All_Specs value
        pcie_v = re.search(
            r"PCIe\s*(?:Gen\s*)?([\d\.]+)\s*[xX]\s*(\d+)",
            text, re.I
        )
        if not pcie_v:
            pcie_v = re.search(r"PCIe\s*([\d\.]+)", text, re.I)
        if pcie_v:
            gen = pcie_v.group(1)
            lanes = pcie_v.group(2) if pcie_v.lastindex and pcie_v.lastindex >= 2 else ""
            extra["pcie_version"] = "PCIe " + gen + (f" x{lanes}" if lanes else "")

        # ── tdp_watt ──────────────────────────────────────────────────────
        # Tìm PSU recommendation rồi suy ngược TGP
        psu_rec = re.search(r"\b(?:PSU|nguon|power)[^0-9]{0,20}(\d{3})\s*W\b", text, re.I)
        tdp_direct = re.search(r"\bTGP\s*[:/]?\s*(\d{2,3})\s*W\b", text, re.I)
        if tdp_direct:
            extra["tdp_watt"] = tdp_direct.group(1) + "W"
        elif psu_rec:
            extra["tdp_watt"] = "~" + str(int(psu_rec.group(1)) - 150) + "W (est.)"

        # ── length_mm ─────────────────────────────────────────────────────
        length_m = re.search(
            r"(?:chieu\s*dai|card|length|kich\s*thuoc)[^\d]{0,15}(\d{3})\s*mm",
            norm, re.I
        )
        if not length_m:
            # Kích thước dạng "285 x 120 x 55mm" — chiều dài là số lớn nhất
            dims = re.findall(r"(\d{3})\s*[xX×]\s*\d+\s*[xX×]\s*\d+", text)
            if dims:
                length_m = None
                extra["length_mm"] = dims[0] + "mm"
        if length_m:
            extra["length_mm"] = length_m.group(1) + "mm"

        # ── power_connectors ─────────────────────────────────────────────
        pwr = re.search(
            r"(\d\s*[xX×]?\s*(?:8[\s\-]pin|6[\s\-]pin|16[\s\-]pin|12VHPWR|12V[\s\-]2x6|12\+4[\s\-]pin))",
            text, re.I
        )
        if not pwr:
            pwr = re.search(r"(12V[\s\-]2x6|12VHPWR|12\+4[\s\-]pin)", text, re.I)
        if pwr:
            extra["power_connectors"] = pwr.group(1)

    # ═══════════════════════════════════════════════════════════════════════
    # RAM
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "RAM":
        # ── ram_height ────────────────────────────────────────────────────
        # FIX: Fill-rate 15.6% → dự kiến 70%+ sau cải tiến
        # Vấn đề gốc: height thường nằm trong All_Specs "kích thước: …"
        # và không có key riêng nên Tầng 1 không bắt được.
        height_val = _parse_ram_height(text, norm)
        if height_val:
            extra["ram_height"] = height_val

        # ── ram_type ──────────────────────────────────────────────────────
        ram_type = re.search(r"\b(DDR[45](?:\s*SDRAM)?)\b", text, re.I)
        if ram_type:
            extra["ram_type"] = ram_type.group(1).upper().replace(" ", "")

        # ── capacity ──────────────────────────────────────────────────────
        # Bắt "2x16GB" / "32GB" / "1x8GB"
        kit_cap = re.search(r"\b(\d)\s*[xX×]\s*(\d+)\s*GB\b", text, re.I)
        if kit_cap:
            total = int(kit_cap.group(1)) * int(kit_cap.group(2))
            extra["capacity"] = str(total) + "GB"
        else:
            solo_cap = re.search(r"\b(\d+)\s*GB\b", text, re.I)
            if solo_cap:
                extra["capacity"] = solo_cap.group(1) + "GB"

        # ── speed_mhz ─────────────────────────────────────────────────────
        spd = re.search(r"\b(\d{4,5})\s*(?:MHz|Mhz|MHZ|MT/s)\b", text, re.I)
        if spd:
            extra["speed_mhz"] = spd.group(1) + "MHz"

        # ── voltage ───────────────────────────────────────────────────────
        volt = re.search(r"\b(1\.[0-9]{1,2})\s*V\b", text, re.I)
        if volt:
            extra["voltage"] = volt.group(1) + "V"

        # ── kit_type ──────────────────────────────────────────────────────
        if re.search(r"\bRGB\b", text, re.I):
            extra.setdefault("kit_type", "RGB")
        elif re.search(r"\bLPX\b|\bLow\s*Profile\b", text, re.I):
            extra.setdefault("kit_type", "Low Profile")

    # ═══════════════════════════════════════════════════════════════════════
    # SSD_HDD
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "SSD_HDD":
        # ── tbw ───────────────────────────────────────────────────────────
        # FIX: Fill-rate 30.7% → key alias đã có nhưng format value quá đa dạng.
        # _parse_tbw xử lý tất cả biến thể.
        tbw_val = _parse_tbw(text, norm)
        if tbw_val:
            extra["tbw"] = tbw_val

        # ── nand_type ─────────────────────────────────────────────────────
        # FIX: Fill-rate 39.8% → bổ sung V-NAND, 3D TLC/QLC, bare TLC/QLC
        nand_val = _parse_nand_type(text, norm)
        if nand_val:
            extra["nand_type"] = nand_val

        # ── interface ─────────────────────────────────────────────────────
        if re.search(r"\bNVMe\b|\bPCIe\s*Gen\s*[345]\b", text, re.I):
            gen = re.search(r"PCIe\s*(?:Gen\s*)?([345])", text, re.I)
            extra.setdefault("interface", "NVMe PCIe Gen " + (gen.group(1) if gen else "?"))
        elif re.search(r"\bSATA\s*(?:III|3|6Gb)\b", text, re.I):
            extra.setdefault("interface", "SATA III")

        # ── read/write speed ──────────────────────────────────────────────
        read_m = re.search(r"(?:doc|read)[^\d]{0,10}(\d{3,5})\s*MB", norm, re.I)
        if read_m:
            extra.setdefault("read_speed", read_m.group(1) + "MB/s")
        write_m = re.search(r"(?:ghi|write)[^\d]{0,10}(\d{3,5})\s*MB", norm, re.I)
        if write_m:
            extra.setdefault("write_speed", write_m.group(1) + "MB/s")

    # ═══════════════════════════════════════════════════════════════════════
    # Nguon (PSU)
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "Nguon":
        # ── efficiency_rating ─────────────────────────────────────────────
        eff = re.search(
            r"(80\s*[Pp]lus\s*(?:Bronze|Gold|Platinum|Titanium|White|Silver)?)",
            text, re.I
        )
        if eff:
            extra["efficiency_rating"] = eff.group(1).strip()

        # ── modularity ────────────────────────────────────────────────────
        # FIX: Mở rộng pattern; bổ sung "day roi" (dây rời = modular)
        # và "ban mo dun" (bán mô-đun = semi-modular)
        if re.search(r"\bFull[\s\-]?Modular\b|day\s*roi\s*hoan\s*toan", norm, re.I):
            extra["modularity"] = "Full Modular"
        elif re.search(
            r"\bSemi[\s\-]?Modular\b|ban\s*mo[\s\-]?dun|ban\s*mo\s*dun"
            r"|day\s*cap\s*dang\s*modular.*?ban",
            norm, re.I
        ):
            extra["modularity"] = "Semi Modular"
        elif re.search(r"\bNon[\s\-]?Modular\b|khong\s*modular|khong\s*thao", norm, re.I):
            extra["modularity"] = "Non-Modular"
        # Fallback: "day roi" không kèm "hoan toan" → Semi
        elif re.search(r"day\s*roi\b", norm, re.I):
            extra["modularity"] = "Semi Modular"

        # ── pcie_5_support ────────────────────────────────────────────────
        # FIX: Bổ sung "12V-2x6" (connector name mới), "PCIe 5.1", "16 pin", "12+4"
        # Data thực tế dùng "pcie 5.1" và "12v-2x6" phổ biến hơn "12vhpwr"
        if re.search(
            r"PCIe\s*5[\.\d]*|12VHPWR|12V[\s\-]2x6|12\+4[\s\-]pin"
            r"|16[\s\-]pin\s*(?:pcie|connector)|pcie\s*gen\s*5",
            text, re.I
        ):
            extra["pcie_5_support"] = "Có"

        # ── protection_features ───────────────────────────────────────────
        # FIX: Fill-rate 42.4% → Tầng 1 đã map "bao ve" nhưng value parsing
        # chỉ lấy raw string dài. Tầng 2 trích mã tiêu chuẩn sạch hơn.
        prot = _parse_protection_features(text, norm)
        if prot:
            extra["protection_features"] = prot

        # ── wattage ───────────────────────────────────────────────────────
        watt_m = re.search(r"\b(\d{3,4})\s*W\b(?!\s*(?:DDR|GHz))", text, re.I)
        if watt_m:
            extra.setdefault("wattage", watt_m.group(1) + "W")

        # ── form_factor ───────────────────────────────────────────────────
        if re.search(r"\bSFX[\s\-]?L?\b", text, re.I):
            extra.setdefault("form_factor", "SFX-L" if re.search(r"SFX[\s\-]?L", text, re.I) else "SFX")
        elif re.search(r"\bATX12V\b|\bATX\b", text, re.I):
            extra.setdefault("form_factor", "ATX")

    # ═══════════════════════════════════════════════════════════════════════
    # Vo_Case
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "Vo_Case":
        # ── gpu_length_max ────────────────────────────────────────────────
        gpu_len = re.search(
            r"(?:GPU|VGA|card\s*do\s*hoa|chieu\s*dai\s*(?:toi\s*da\s*)?(?:gpu|vga))"
            r"[^\d|]{0,30}(\d{3})\s*mm",
            norm, re.I
        )
        if not gpu_len:
            gpu_len = re.search(
                r"(\d{3})\s*mm[^\|]{0,30}(?:GPU|VGA|card\s*do\s*hoa)",
                norm, re.I
            )
        if gpu_len:
            extra["gpu_length_max"] = gpu_len.group(1) + "mm"

        # ── cpu_cooler_height_max ─────────────────────────────────────────
        cpu_cool = re.search(
            r"(?:cpu|tan\s*nhiet|cooler\s*height|chieu\s*cao\s*(?:tan|cpu))"
            r"[^\d|]{0,20}(\d{2,3})\s*mm",
            norm, re.I
        )
        if cpu_cool:
            extra["cpu_cooler_height_max"] = cpu_cool.group(1) + "mm"

        # ── case_type ─────────────────────────────────────────────────────
        if re.search(r"\bMid[\s\-]?Tower\b", text, re.I):
            extra["case_type"] = "Mid Tower"
        elif re.search(r"\bFull[\s\-]?Tower\b", text, re.I):
            extra["case_type"] = "Full Tower"
        elif re.search(r"\bMini[\s\-]?Tower\b|\bMini[\s\-]?ITX\s*Case\b", text, re.I):
            extra["case_type"] = "Mini Tower"
        elif re.search(r"\bSmall\s*Form\s*Factor\b|\bSFF\b", text, re.I):
            extra["case_type"] = "SFF"

        # ── drive_bays ────────────────────────────────────────────────────
        bays = re.findall(
            r"(\d+)\s*[xX×]?\s*(HDD|SSD|3[\.\s]?5[\"'']?|2[\.\s]?5[\"'']?)",
            text, re.I
        )
        if bays:
            extra["drive_bays"] = ", ".join(
                [f"{m[0]}x {m[1].strip()}" for m in bays[:4]]
            )

        # ── psu_position ──────────────────────────────────────────────────
        # FIX: Fill-rate 22.5% → Mở rộng match đầy đủ 4 hướng.
        # Tầng 1 đã map key "vi tri dat nguon" / "vi tri nguon" nhưng value
        # cần được chuẩn hóa thành Bottom / Top / Side / Front.
        # Regex cần dùng norm để bỏ dấu tiếng Việt.
        psu_m = re.search(
            r"(?:vi\s*tri\s*(?:dat\s*)?nguon|psu\s*(?:position|type))"
            r"[^\|]{0,60}",
            norm, re.I
        )
        if psu_m:
            seg = psu_m.group(0).lower()
            if any(x in seg for x in ["duoi", "day", "bottom", "gia do phia duoi",
                                       "nam duoi", "duoi day", "duoi cung"]):
                extra["psu_position"] = "Bottom"
            elif any(x in seg for x in ["tren", "top", "upper", "above", "phia tren"]):
                extra["psu_position"] = "Top"
            elif any(x in seg for x in ["hong", "side", "ben hong"]):
                extra["psu_position"] = "Side"
            elif any(x in seg for x in ["truoc", "front"]):
                extra["psu_position"] = "Front"
            elif any(x in seg for x in ["nam dung", "vertical"]):
                extra["psu_position"] = "Vertical"
        # Fallback bare keyword khi không có key đầy đủ
        if not extra.get("psu_position"):
            if re.search(r"psu\s*position[^\|]{0,20}bottom", norm, re.I):
                extra["psu_position"] = "Bottom"
            elif re.search(r"psu\s*position[^\|]{0,20}(?:upper|top)", norm, re.I):
                extra["psu_position"] = "Top"

        # ── radiator_support ─────────────────────────────────────────────
        # FIX: Fill-rate 33.6% → Quét kích thước AIO trong context fan/radiator
        # Ưu tiên size lớn nhất được hỗ trợ (360 > 280 > 240 > 120)
        rad_ctx = re.search(
            r"(?:aio|radiator|tan\s*nuoc|nuoc|lam\s*mat)[^\|]{0,80}",
            norm, re.I
        )
        if rad_ctx:
            sizes = re.findall(r"\b(120|140|240|280|360|420)\s*mm", rad_ctx.group(0), re.I)
            if sizes:
                best = max(sizes, key=int)
                extra["radiator_support"] = best + "mm"
        # Fallback: fan support block thường chứa max rad size
        if not extra.get("radiator_support"):
            sizes = re.findall(r"\b(240|280|360|420)\s*mm", norm, re.I)
            if sizes:
                extra["radiator_support"] = max(sizes, key=int) + "mm"

        # ── front_io ──────────────────────────────────────────────────────
        usb3 = re.findall(r"(\d+)\s*[xX×]?\s*USB\s*3[\.\s]?[0-2]", text, re.I)
        usb2 = re.findall(r"(\d+)\s*[xX×]?\s*USB\s*2[\.\s]?0", text, re.I)
        usbc = re.findall(r"(\d+)\s*[xX×]?\s*USB[\s\-]?(?:Type[\s\-]?)?C", text, re.I)
        if usb3 or usb2 or usbc:
            parts = []
            if usb3:
                parts.append(f"{usb3[0]}x USB 3.0")
            if usbc:
                parts.append(f"{usbc[0]}x USB-C")
            if usb2:
                parts.append(f"{usb2[0]}x USB 2.0")
            extra["front_io"] = ", ".join(parts)

    # ═══════════════════════════════════════════════════════════════════════
    # Tan_Nhiet (CẢnh báo: file thực chất là CASE data)
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "Tan_Nhiet":
        # ── tdp_rating ────────────────────────────────────────────────────
        # FIX: Fill-rate 0.9% do file là CASE data.
        # Khi có dữ liệu tản nhiệt thực sự, pattern sẽ bắt được.
        # Pattern: "250W TDP", "TDP: 250W", "250 Watt"
        tdp_m = re.search(
            r"\b(?:TDP|tdp\s*rating|toa\s*nhiet)\s*[:/]?\s*(\d{2,3})\s*W\b",
            text, re.I
        )
        if not tdp_m:
            tdp_m = re.search(
                r"\b(\d{2,3})\s*W(?:att)?\b(?![/\-]\s*\d)",  # tránh "12V/5A"
                text, re.I
            )
        if tdp_m:
            w_idx = 1 if tdp_m.lastindex == 1 else (2 if tdp_m.lastindex == 2 else 1)
            extra["tdp_rating"] = tdp_m.group(1) + "W"

        # ── radiator_size ─────────────────────────────────────────────────
        rad = re.search(r"\b(120|140|240|280|360|420)\s*mm\b", text, re.I)
        if rad:
            extra["radiator_size"] = rad.group(1) + "mm"

        # ── fan_size ──────────────────────────────────────────────────────
        fan = re.search(
            r"(\d)\s*[xX×]\s*(120|140|200)\s*mm\s*(?:fan|quat|quạt)",
            text, re.I
        )
        if not fan:
            fan = re.search(r"\b(120|140|200)\s*mm\s*(?:fan|quat|quạt)", text, re.I)
        if fan:
            extra["fan_size"] = (
                f"{fan.group(1)}x {fan.group(2)}mm"
                if fan.lastindex == 2 else fan.group(1) + "mm"
            )

        # ── socket_support ────────────────────────────────────────────────
        sockets = re.findall(
            r"\b(LGA\s*\d{3,4}|AM[45]\b|TR4\b|sTRX4\b|LGA\d{3,4})",
            text, re.I
        )
        if sockets:
            extra["socket_support"] = " / ".join(
                dict.fromkeys([s.upper().replace(" ", "") for s in sockets])
            )

    # ═══════════════════════════════════════════════════════════════════════
    # Man_Hinh (Màn hình — CẢnh báo: file thực chất là VGA data)
    # Regex bên dưới sẽ có tác dụng khi file được scrape đúng.
    # Khi file là VGA data, Man_Hinh schema không khớp → fill-rate thấp là
    # expected (xem DATA_LABEL_BUG trong pipeline).
    # ═══════════════════════════════════════════════════════════════════════
    elif component_type == "Man_Hinh":
        # ── screen_size ───────────────────────────────────────────────────
        sz = re.search(r"\b(\d{2}(?:\.\d)?)\s*(?:inch|\"|\u201d|\'|in\b)", text, re.I)
        if sz:
            extra["screen_size"] = sz.group(1) + '"'

        # ── resolution ────────────────────────────────────────────────────
        if re.search(r"\b(?:4K|UHD|3840\s*[xX×]\s*2160)\b", text, re.I):
            extra["resolution"] = "4K UHD (3840×2160)"
        elif re.search(r"\b(?:QHD|WQHD|1440p|2560\s*[xX×]\s*1440)\b", text, re.I):
            extra["resolution"] = "QHD (2560×1440)"
        elif re.search(r"\b(?:FHD|Full\s*HD|1080p|1920\s*[xX×]\s*1080)\b", text, re.I):
            extra["resolution"] = "FHD (1920×1080)"
        else:
            res_m = re.search(r"(\d{3,4})\s*[xX×]\s*(\d{3,4})", text)
            if res_m:
                extra["resolution"] = f"{res_m.group(1)}×{res_m.group(2)}"

        # ── panel_type ────────────────────────────────────────────────────
        # FIX: Fill-rate 23.6% → thêm Nano-IPS, Fast IPS, QLED, Mini-LED
        if re.search(r"\bOLED\b", text, re.I):
            extra["panel_type"] = "OLED"
        elif re.search(r"\bNano[\s\-]?IPS\b", text, re.I):
            extra["panel_type"] = "Nano-IPS"
        elif re.search(r"\bFast[\s\-]?IPS\b", text, re.I):
            extra["panel_type"] = "Fast-IPS"
        elif re.search(r"\bIPS\b", text, re.I):
            extra["panel_type"] = "IPS"
        elif re.search(r"\bVA\b|\bMVA\b|\bCVA\b", text, re.I):
            extra["panel_type"] = "VA"
        elif re.search(r"\bTN\b", text, re.I):
            extra["panel_type"] = "TN"
        elif re.search(r"\bQLED\b|\bQuantum\s*Dot\b", text, re.I):
            extra["panel_type"] = "QLED"
        elif re.search(r"\bMini[\s\-]?LED\b", text, re.I):
            extra["panel_type"] = "Mini-LED"

        # ── refresh_rate ──────────────────────────────────────────────────
        # FIX: Fill-rate 29.8% → pattern chặt chẽ, tránh nhầm với clock MHz
        # Hợp lệ: 60/75/100/120/144/165/240/280/360/480 Hz
        VALID_HZ = {60, 75, 100, 120, 144, 165, 240, 280, 360, 480}
        rr_m = re.search(
            r"\b(\d{2,3})\s*(?:Hz|hz|HZ|Hz\b)",
            text, re.I
        )
        if rr_m and int(rr_m.group(1)) in VALID_HZ:
            extra["refresh_rate"] = rr_m.group(1) + "Hz"
        elif rr_m:
            # Nếu không trong whitelist nhưng là số hợp lý (50–500Hz)
            val = int(rr_m.group(1))
            if 50 <= val <= 500:
                extra["refresh_rate"] = rr_m.group(1) + "Hz"

        # ── response_time ─────────────────────────────────────────────────
        rt_m = re.search(
            r"\b([\d\.]+)\s*ms\b(?:\s*(?:GTG|GtG|gray[\s\-]to[\s\-]gray))?",
            text, re.I
        )
        if rt_m:
            extra["response_time"] = rt_m.group(1) + "ms"

        # ── hdr_support ───────────────────────────────────────────────────
        # FIX: Fill-rate 3.8% → thêm "True HDR", "Dolby Vision", "HDR10"
        hdr_m = re.search(
            r"\b(HDR\s*\d{3,4}|True\s*HDR|HDR10\+?|Dolby\s*Vision|DisplayHDR\s*\d+)\b",
            text, re.I
        )
        if hdr_m:
            extra["hdr_support"] = hdr_m.group(1).strip()
        elif re.search(r"\bHDR\b", text, re.I):
            extra["hdr_support"] = "HDR"

        # ── connectivity ──────────────────────────────────────────────────
        ports = []
        dp = re.search(r"(\d+)\s*[xX×]?\s*DisplayPort|(\d+)\s*DP\b", text, re.I)
        hdmi = re.search(r"(\d+)\s*[xX×]?\s*HDMI", text, re.I)
        usbc = re.search(r"(\d+)\s*[xX×]?\s*USB[\s\-]?C", text, re.I)
        if dp:
            n = dp.group(1) or dp.group(2) or "1"
            ports.append(f"{n}x DP")
        if hdmi:
            ports.append(f"{hdmi.group(1)}x HDMI")
        if usbc:
            ports.append(f"{usbc.group(1)}x USB-C")
        if ports:
            extra["connectivity"] = ", ".join(ports)

    return extra


# ---------------------------------------------------------------------------
# Quick smoke test (chạy trực tiếp để verify)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    TEST_CASES = [
        # (component, text, expected_fields)
        ("CPU",
         "Intel Core i5-13400 (UHD 730) | nhân đồ họa tích hợp: Intel UHD Graphics 730 | cache: 20MB | 2.5GHz / 4.6GHz",
         ["igpu", "cache", "base_boost_clock"]),

        ("RAM",
         "RAM G.Skill 32GB DDR5 6000MHz | kích thước: 133.35 x 40 x 8 mm | điện áp: 1.35V",
         ["ram_height", "ram_type", "capacity", "speed_mhz", "voltage"]),

        ("RAM",
         "RAM Kingston LPX | height: 42 mm / 1.65 inch",
         ["ram_height"]),

        ("SSD_HDD",
         "SSD Samsung 1TB NVMe PCIe Gen4 | tbw: 600tb | 3D TLC NAND | tốc độ đọc: 7000 MB/s",
         ["tbw", "nand_type", "read_speed"]),

        ("Nguon",
         "PSU Corsair RM1000x 1000W 80 Plus Gold Full Modular | PCIe 5.1 | OVP / OCP / SCP / UVP / OPP / OTP",
         ["efficiency_rating", "modularity", "pcie_5_support", "protection_features", "wattage"]),

        ("Vo_Case",
         "Case NZXT H9 Flow | vị trí đặt nguồn: phía dưới | hỗ trợ AIO 360mm | Mid Tower",
         ["psu_position", "radiator_support", "case_type"]),

        ("Man_Hinh",
         "Monitor LG 27GP850-B 27 inch QHD IPS 165Hz 1ms GTG | HDR400",
         ["screen_size", "resolution", "panel_type", "refresh_rate", "response_time", "hdr_support"]),

        ("Nguon",
         "Nguồn Seasonic Focus GX 850W | bảo vệ: OVP/OCP/SCP/UVP/OPP/OTP | Semi Modular",
         ["protection_features", "modularity"]),
    ]

    print("=" * 70)
    print("SMOKE TEST — extract_fallback v2")
    print("=" * 70)
    all_pass = True
    for comp, txt, expected in TEST_CASES:
        result = extract_fallback(txt, comp)
        ok = all(k in result for k in expected)
        status = "✅ PASS" if ok else "❌ FAIL"
        if not ok:
            all_pass = False
        print(f"\n{status} [{comp}]")
        print(f"  Input : {txt[:80]}...")
        for k in expected:
            v = result.get(k, "—MISSING—")
            mark = "  ✓" if k in result else "  ✗"
            print(f"{mark} {k:<25} = {v}")

    print("\n" + "=" * 70)
    print("KẾT QUẢ:", "✅ TẤT CẢ PASS" if all_pass else "❌ CÓ LỖI")
    print("=" * 70)