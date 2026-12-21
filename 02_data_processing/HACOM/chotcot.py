# =============================================================================
# hacom_component_standardizer.py
# Hệ thống chuẩn hóa dữ liệu tự động cho 9 loại linh kiện PC — phiên bản HACOM
# Author : Senior Data Pipeline Engineer
# Project: DACSM — AI Dự đoán giá linh kiện máy tính
#
# USAGE (quick start):
#   from hacom_component_standardizer import ComponentStandardizer
#
#   # Chế độ 1 — File chứa cột JSON nén (VD: RAW_Hacom_CPU.csv)
#   std = ComponentStandardizer(component="CPU")
#   df  = std.run(input_csv="RAW_Hacom_CPU.csv",    mode="JSON_UNPACKER",     json_col="specifications")
#
#   # Chế độ 2 — File có nhiều cột phân tán (VD: PARSED_RAW_Hacom_CPU.csv)
#   std = ComponentStandardizer(component="CPU")
#   df  = std.run(input_csv="PARSED_RAW_Hacom_CPU.csv", mode="SMART_COLUMN_MAPPER")
#
#   # Lưu kết quả
#   df.to_csv("hacom_CPU.csv", index=False)
# =============================================================================

from __future__ import annotations

import json
import os
import re
import unicodedata
import warnings
from pathlib import Path
from typing import Any

import pandas as pd
from thefuzz import process as fuzz_process, fuzz

warnings.filterwarnings("ignore")

# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  ⚙️  PROJECT CONFIG — Chỉnh INPUT_DIR, OUTPUT_DIR và BATCH_JOBS tại đây.
#      Không cần sửa bất kỳ thứ gì khác trong file.
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

# ── Thư mục chứa các file CSV thô (phân loại theo từng linh kiện) ────────────
INPUT_DIR = r"D:\DACSM\02_data_processing\HACOM\hacom\linhkien\Phan_Loai_Linh_Kien"

# ── Thư mục đích — file hacom_<COMPONENT>.csv sẽ được lưu tại đây ───────────
OUTPUT_DIR = r"D:\DACSM\02_data_processing\HACOM\hacom\linhkien"

# ── Danh sách jobs ────────────────────────────────────────────────────────────
#    component : tên linh kiện (khớp SCHEMA_REGISTRY)
#    input     : đường dẫn file CSV đầu vào
#    mode      : "AUTO" | "JSON_UNPACKER" | "SMART_COLUMN_MAPPER"
#    json_col  : (tuỳ chọn) cột chứa JSON nén — mặc định "specifications"
BATCH_JOBS = [
    {"component": "CPU",       "input": os.path.join(INPUT_DIR, "RAW_Hacom_CPU.csv"),      "mode": "AUTO"},
    {"component": "Mainboard", "input": os.path.join(INPUT_DIR, "RAW_Hacom_Mainboard.csv"),"mode": "AUTO"},
    {"component": "VGA",       "input": os.path.join(INPUT_DIR, "RAW_Hacom_VGA.csv"),      "mode": "AUTO"},
    {"component": "RAM",       "input": os.path.join(INPUT_DIR, "RAW_Hacom_RAM.csv"),      "mode": "AUTO"},
    {"component": "SSD_HDD",   "input": os.path.join(INPUT_DIR, "RAW_Hacom_Storage.csv"),  "mode": "AUTO"},
    {"component": "Nguon",     "input": os.path.join(INPUT_DIR, "RAW_Hacom_Nguon.csv"),    "mode": "AUTO"},
    {"component": "Tan_Nhiet", "input": os.path.join(INPUT_DIR, "RAW_Hacom_Cooler.csv"),   "mode": "AUTO"},
    {"component": "Vo_Case",   "input": os.path.join(INPUT_DIR, "RAW_Hacom_Case.csv"),     "mode": "AUTO"},
    {"component": "Man_Hinh",  "input": os.path.join(INPUT_DIR, "RAW_Hacom_ManHinh.csv"),  "mode": "AUTO"},
]

# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 1 — SCHEMA REGISTRY
#  Định nghĩa đầy đủ schema + bảng alias (tên khoá JSON / tên cột thô)
#  cho cả 9 loại linh kiện dựa trên các file TRAIN_READY thực tế.
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

# Các cột meta chung cho mọi linh kiện
_META_COLS = ["product_name", "sku", "price", "product_url", "brand", "shop_name", "category"]

# ── Schema Registry ────────────────────────────────────────────────────────
# Format:
#   "COMPONENT": {
#       "schema_cols": [...],          # thứ tự cột khớp TRAIN_READY
#       "field_aliases": {             # target_col → [list of raw keys]
#           "target_col": ["alias1", "alias2", ...],
#       }
#   }
SCHEMA_REGISTRY: dict[str, dict] = {

    # ── CPU ──────────────────────────────────────────────────────────────────
    "CPU": {
        "schema_cols": _META_COLS + [
            "socket", "cores_threads", "base_boost_clock",
            "cache", "tdp_watt", "max_ram_speed", "igpu",
        ],
        "field_aliases": {
            "product_name"   : ["product_name", "tên sản phẩm", "tên cpu"],
            "sku"            : ["sku", "product_code", "part_number", "mã sp", "model"],
            "price"          : ["price", "current_price", "giá"],
            "product_url"    : ["product_url", "url", "link"],
            "brand"          : ["brand", "thương hiệu", "tên hãng", "thương hiệu cpu", "hãng",
                                 "nhà sản xuất", "nhà sx", "nha san xuat"],
            "shop_name"      : ["shop_name", "source_shop"],
            "category"       : ["category", "danh mục"],
            "socket"         : ["socket", "socket cpu", "loại socket"],
            "cores_threads"  : ["cores_threads", "nhân / luồng"],
            "base_boost_clock": ["base_boost_clock", "tốc độ xử lý", "tần số",
                                  "clock speed", "tốc độ cpu", "xung nhịp",
                                  "xung nhịp tối đa",
                                  "xung nhịp đơn nhân tối đa",
                                  "xung nhịp cơ bản", "xung cơ bản",
                                  "cấu trúc cpu",
                                  "tốc độ cơ bản",          # ← HACOM
                                  "tần số turbo tối đa"],    # ← HACOM
            "cache"          : ["cache", "bộ nhớ đệm", "l3 cache", "bộ đệm",
                                 "tổng bộ nhớ đệm",
                                 "tong bo nho dem",
                                 "cache"],                   # ← HACOM (tường minh)
            "tdp_watt"       : ["tdp_watt", "tiêu thụ điện năng", "tdp", "watt",
                                 "công suất",
                                 "tdp cơ bản", "tdp tối đa",
                                 "điện năng tiêu thụ"],
            "max_ram_speed"  : ["max_ram_speed", "ram hỗ trợ", "tốc độ ram",
                                 "bộ nhớ hỗ trợ", "ram support",
                                 "ram hỗ trợ (jedec)",
                                 "hỗ trợ ram tối đa"],
            "igpu"           : ["igpu", "đồ họa tích hợp", "integrated graphics",
                                 "gpu tích hợp", "card đồ họa tích hợp",
                                 "card đồ họa", "vga",
                                 "đồ họa tích hợp"],
        },
    },

    # ── Mainboard ─────────────────────────────────────────────────────────────
    "Mainboard": {
        "schema_cols": _META_COLS + [
            "socket", "chipset", "form_factor", "ram_type",
            "ram_slots", "m2_slots", "pcie_version",
        ],
        "field_aliases": {
            "product_name": ["product_name", "tên sản phẩm"],
            "sku"         : ["sku", "product_code", "mã sp", "model"],
            "price"       : ["price", "current_price", "giá"],
            "product_url" : ["product_url", "url"],
            "brand"       : ["brand", "thương hiệu", "tên hãng", "hãng",
                              "nhà sản xuất", "nhà sx"],
            "shop_name"   : ["shop_name", "source_shop"],
            "category"    : ["category", "danh mục"],
            "socket"      : ["socket", "cpu socket", "socket hỗ trợ",
                              "socket cpu", "loại socket",
                              "cpu hỗ trợ",                  # ← MZ: "CPU hỗ trợ: AMD Ryzen 7000 Series CPU Socket AM5"
                              "cpu hỗ trợ"],                 # ← HACOM (đã có sẵn, giữ nguyên)
            "chipset"     : ["chipset", "chip", "chip cầu bắc", "mainboard chipset"],
            "form_factor" : ["form_factor",
                              "mainboard form factor",
                              "kiểu dáng",
                              "chuẩn mainboard", "form factor", "chuẩn board",
                              "yếu tố hình thức"],           # ← HACOM: Google Dịch "Form Factor"
            "ram_type"    : ["ram_type",
                              "ram hỗ trợ",
                              "hỗ trợ ram",
                              "loại ram", "chuẩn ram", "ram support",
                              "ram hỗ trợ"],                 # ← HACOM (đã có sẵn)
            "ram_slots"   : ["ram_slots",
                              "khe ram", "số khe ram",       # ← MZ: tường minh
                              "hỗ trợ ram",                  # ← MZ: thông tin khe gộp trong đây
                              "ram hỗ trợ", "memory slots",
                              "ram hỗ trợ"],                 # ← HACOM (đã có sẵn)
            "m2_slots"    : ["m2_slots",
                              "khe m.2", "số khe m.2", "m.2 slots",   # ← MZ: tường minh
                              "hỗ trợ ổ cứng",                         # ← MZ: "Hỗ trợ ổ cứng" chứa thông tin M.2
                              "ổ cứng hỗ trợ",                         # ← HACOM: viết ngược lại
                              "lưu trữ mở rộng", "m2"],
            "pcie_version": ["pcie_version",
                              "khe cắm mở rộng",                       # ← MZ: 96%
                              "bus standard",                          # ← MZ: cách ghi khác
                              "phiên bản pcie", "pcie", "pci express", "pci-e version"],
        },
    },

    # ── VGA ───────────────────────────────────────────────────────────────────
    "VGA": {
        "schema_cols": _META_COLS + [
            "gpu_chipset", "vram_capacity", "vram_type", "bus_width",
            "pcie_version", "tdp_watt", "length_mm", "power_connectors",
        ],
        "field_aliases": {
            "product_name"    : ["product_name", "tên sản phẩm"],
            "sku"             : ["sku", "product_code", "mã sp", "model"],
            "price"           : ["price", "current_price", "giá"],
            "product_url"     : ["product_url", "url"],
            "brand"           : ["brand", "thương hiệu", "tên hãng",
                                  "nhà sản xuất", "nhà sx"],
            "shop_name"       : ["shop_name", "source_shop"],
            "category"        : ["category", "danh mục"],
            "gpu_chipset"     : ["gpu_chipset",
                                  "graphic engine",
                                  "chip đồ họa", "gpu", "chipset", "chip vga",
                                  "xung nhịp gpu", "nhân đồ họa"],
            "vram_capacity"   : ["vram_capacity",
                                  "bộ nhớ",
                                  "dung lượng bộ nhớ",
                                  "dung lượng vram", "memory size", "vram", "ram đồ họa"],
            "vram_type"       : ["vram_type",
                                  "loại bộ nhớ",
                                  "memory type", "loại ram đồ họa", "gddr"],
            "bus_width"       : ["bus_width",
                                  "giao diện bộ nhớ",
                                  "bus width",
                                  "băng thông bộ nhớ", "memory bus", "độ rộng bus"],
            "pcie_version"    : ["pcie_version",
                                  "bus standard",
                                  "chuẩn kết nối", "pcie", "khe cắm"],
            "tdp_watt"        : ["tdp_watt",
                                  "psu khuyến nghị",
                                  "nguồn khuyến nghị",       # ← HACOM
                                  "graphics card power",     # ← HACOM: tiếng Anh thuần
                                  "tdp", "tiêu thụ điện", "watt", "tgp"],
            "length_mm"       : ["length_mm",
                                  "kích thước",
                                  "chiều dài card", "card length", "dài"],
            "power_connectors": ["power_connectors",
                                  "kết nối nguồn",
                                  "cổng cấp nguồn",
                                  "đầu cắm nguồn", "power connector", "nguồn cấp"],
        },
    },

    # ── RAM ───────────────────────────────────────────────────────────────────
    "RAM": {
        "schema_cols": _META_COLS + [
            "ram_type", "capacity", "speed_mhz", "bus_latency",
            "kit_type", "ram_height", "voltage",
        ],
        "field_aliases": {
            "product_name": ["product_name", "tên sản phẩm"],
            "sku"         : ["sku", "product_code", "mã sp", "model"],
            "price"       : ["price", "current_price", "giá"],
            "product_url" : ["product_url", "url"],
            "brand"       : ["brand", "thương hiệu", "tên hãng",
                              "nhà sản xuất", "nhà sx"],
            "shop_name"   : ["shop_name", "source_shop"],
            "category"    : ["category", "danh mục"],
            "ram_type"    : ["ram_type",
                              "chuẩn ram", "chuẩn RAM",
                              "loại ram", "loại RAM",
                              "loại", "type", "ddr"],
            "capacity"    : ["capacity",
                              "dung lượng",
                              "dung lượng ram", "dung lượng RAM",
                              "gb", "memory size"],
            "speed_mhz"   : ["speed_mhz",
                              "bus hỗ trợ",
                              "tốc độ bus ram", "tốc độ Bus RAM",
                              "bus ram",
                              "tốc độ", "tần số", "mhz", "mt/s", "xung nhịp ram",
                              "bus"],                        # ← HACOM
            "bus_latency" : ["bus_latency",
                              "cas latency", "CAS Latency",
                              "cas Latency",
                              "latency",
                              "độ trễ", "cas", "cl", "timing"],
            "kit_type"    : ["kit_type",
                              "overclock", "OverClock", "Overclock",
                              "dạng kit", "kit", "số thanh", "single/dual",
                              "đóng gói"],                   # ← HACOM: "Đóng gói: 2 thanh"
            "ram_height"  : ["ram_height", "chiều cao tản nhiệt", "height", "cao",
                              "tản nhiệt"],
            "voltage"     : ["voltage",
                              "điện áp", "điện Áp",
                              "volt", "v", "operating voltage"],
        },
    },

    # ── SSD_HDD ───────────────────────────────────────────────────────────────
    "SSD_HDD": {
        "schema_cols": _META_COLS + [
            "capacity", "form_factor", "interface", "read_speed",
            "write_speed", "nand_type", "tbw",
        ],
        "field_aliases": {
            "product_name": ["product_name", "tên sản phẩm"],
            "sku"         : ["sku", "product_code", "mã sp", "model"],
            "price"       : ["price", "current_price", "giá"],
            "product_url" : ["product_url", "url"],
            "brand"       : ["brand", "thương hiệu", "tên hãng",
                              "nhà sản xuất", "nhà sx"],
            "shop_name"   : ["shop_name", "source_shop"],
            "category"    : ["category", "danh mục"],
            "capacity"    : ["capacity",
                              "dung lượng",
                              "dung lượng ổ cứng",
                              "storage capacity", "gb", "tb"],
            "form_factor" : ["form_factor",
                              "form factor",
                              "kích thước",
                              "chuẩn", "m.2", "2.5 inch"],
            "interface"   : ["interface",
                              "chuẩn giao tiếp",
                              "chuẩn kết nối",
                              "giao tiếp", "cổng kết nối", "sata", "nvme"],
            "read_speed"  : ["read_speed",
                              "tốc độ đọc",
                              "tốc độ đọc tuần tự",
                              "sequential read", "đọc tuần tự",
                              "tốc độ đọc tối đa"],          # ← HACOM
            "write_speed" : ["write_speed",
                              "tốc độ ghi",
                              "tốc độ ghi tuần tự",
                              "sequential write", "ghi tuần tự",
                              "tốc độ ghi tối đa"],          # ← HACOM
            "nand_type"   : ["nand_type",
                              "nand flash", "NAND Flash",
                              "nand", "NAND",
                              "loại nand", "tlc", "qlc", "slc", "mlc"],
            "tbw"         : ["tbw", "TBW",
                              "độ bền (tbw)", "Độ bền (TBW)",
                              "tuổi thọ ghi", "endurance", "total bytes written"],
        },
    },

    # ── Nguon (PSU) ───────────────────────────────────────────────────────────
    "Nguon": {
        "schema_cols": _META_COLS + [
            "wattage", "efficiency_rating", "modularity", "form_factor",
            "pcie_5_support", "protection_features",
        ],
        "field_aliases": {
            "product_name"       : ["product_name", "tên sản phẩm"],
            "sku"                : ["sku", "product_code", "mã sp", "model"],
            "price"              : ["price", "current_price", "giá"],
            "product_url"        : ["product_url", "url"],
            "brand"              : ["brand", "thương hiệu", "tên hãng", "nhà sản xuất", "nhà sx"],
            "shop_name"          : ["shop_name", "source_shop"],
            "category"           : ["category", "danh mục"],
            "wattage"            : ["wattage", "công suất", "watt", "w",
                                     "tổng công suất", "rated power"],
            "efficiency_rating"  : ["efficiency_rating", "hiệu suất", "80 plus", "80plus",
                                     "chứng nhận", "efficiency", "chứng chỉ"],
            "modularity"         : ["modularity", "dạng dây", "modular", "semi-modular",
                                     "non-modular", "cable management", "kiểu dây"],
            "form_factor"        : ["form_factor", "chuẩn", "atx", "sfx",
                                     "kích thước nguồn", "kích thước"],
            "pcie_5_support"     : ["pcie_5_support", "hỗ trợ pcie 5.0", "12vhpwr",
                                     "16 pin", "pcie5", "600w connector"],
            "protection_features": ["protection_features", "bảo vệ", "ovp", "ocp",
                                     "tính năng bảo vệ", "protection", "tính năng"],
        },
    },

    # ── Tan_Nhiet (Cooler) ────────────────────────────────────────────────────
    "Tan_Nhiet": {
        "schema_cols": _META_COLS + [
            "cooler_type", "socket_support", "tdp_rating",
            "height_mm", "radiator_size", "ram_clearance",
        ],
        "field_aliases": {
            "product_name"  : ["product_name", "tên sản phẩm"],
            "sku"           : ["sku", "product_code", "mã sp", "model"],
            "price"         : ["price", "current_price", "giá"],
            "product_url"   : ["product_url", "url"],
            "brand"         : ["brand", "thương hiệu", "tên hãng",
                                "nhà sản xuất", "nhà sx"],
            "shop_name"     : ["shop_name", "source_shop"],
            "category"      : ["category", "danh mục"],
            "cooler_type"   : ["cooler_type",
                                "tản nhiệt",
                                "loại tản nhiệt",
                                "kiểu tản", "aio", "air cooler", "tản khí", "tản nước"],
            "socket_support": ["socket_support",
                                "thiết bị tương thích",
                                "socket hỗ trợ", "tương thích socket",
                                "compatible socket", "socket",
                                "compatibility"],            # ← HACOM
            "tdp_rating"    : ["tdp_rating",
                                "khả năng tản nhiệt", "tdp hỗ trợ",
                                "heat dissipation", "w tản nhiệt",
                                "tản nhiệt tối đa"],
            "height_mm"     : ["height_mm",
                                "kích thước tản",
                                "chiều cao", "height", "cao mm",
                                "overall dimension"],        # ← HACOM
            "radiator_size" : ["radiator_size",
                                "kích thước radiator",
                                "kích thước tản nhiệt nước",
                                "radiator", "aio size", "mm radiator"],
            "ram_clearance" : ["ram_clearance", "khoảng trống ram",
                                "ram height clearance", "ram clearance"],
        },
    },

    # ── Vo_Case ───────────────────────────────────────────────────────────────
    "Vo_Case": {
        "schema_cols": _META_COLS + [
            "case_type", "supported_mainboards", "gpu_length_max",
            "cpu_cooler_height_max", "radiator_support", "airflow_design",
            "psu_length_max", "drive_bays",
        ],
        "field_aliases": {
            "product_name"         : ["product_name", "tên sản phẩm"],
            "sku"                  : ["sku", "product_code", "mã sp", "model"],
            "price"                : ["price", "current_price", "giá"],
            "product_url"          : ["product_url", "url"],
            "brand"                : ["brand", "thương hiệu", "tên hãng",
                                       "nhà sản xuất", "nhà sx"],
            "shop_name"            : ["shop_name", "source_shop"],
            "category"             : ["category", "danh mục"],
            "case_type"            : ["case_type",
                                       "case form factor",
                                       "loại case", "dạng thùng máy",
                                       "tower type", "midi tower", "full tower"],
            "supported_mainboards" : ["supported_mainboards",
                                       "hỗ trợ mainboard",
                                       "mainboard hỗ trợ",
                                       "tương thích board", "form factor support"],
            "gpu_length_max"       : ["gpu_length_max",
                                       "độ dài gpu tối đa",
                                       "chiều dài vga tối đa",
                                       "max gpu length", "vga length"],
            "cpu_cooler_height_max": ["cpu_cooler_height_max",
                                       "chiều cao tối đa tản nhiệt cpu",
                                       "chiều cao tối đa tản nhiệt CPU",
                                       "max cooler height", "cpu cooler clearance"],
            "radiator_support"     : ["radiator_support",
                                       "radiator support",
                                       "hỗ trợ radiator",
                                       "radiator compatible", "aio support"],
            "airflow_design"       : ["airflow_design",
                                       "fan support",
                                       "thiết kế luồng gió", "airflow", "mesh", "luồng khí"],
            "psu_length_max"       : ["psu_length_max",
                                       "độ dài psu tối đa",
                                       "chiều dài nguồn tối đa",
                                       "max psu length", "psu clearance"],
            "drive_bays"           : ["drive_bays",
                                       "khay ổ cứng",
                                       "bay ổ đĩa", "hdd bays", "ssd bays", "storage bays"],
        },
    },

    # ── Man_Hinh (Monitor) ────────────────────────────────────────────────────
    "Man_Hinh": {
        "schema_cols": _META_COLS + [
            "screen_size", "resolution", "panel_type", "refresh_rate",
            "response_time", "hdr_support", "connectivity",
        ],
        "field_aliases": {
            "product_name"  : ["product_name", "tên sản phẩm"],
            "sku"           : ["sku", "product_code", "mã sp", "model"],
            "price"         : ["price", "current_price", "giá"],
            "product_url"   : ["product_url", "url"],
            "brand"         : ["brand", "thương hiệu", "tên hãng", "nhà sản xuất", "nhà sx"],
            "shop_name"     : ["shop_name", "source_shop"],
            "category"      : ["category", "danh mục"],
            "screen_size"   : ["screen_size", "kích thước màn hình",
                                "kích thước", "inch", "size"],
            "resolution"    : ["resolution", "độ phân giải", "1080p", "1440p", "4k"],
            "panel_type"    : ["panel_type", "loại tấm nền",
                                "loại màn hình", "ips", "va", "tn", "oled"],
            "refresh_rate"  : ["refresh_rate", "tần số quét", "hz", "144hz"],
            "response_time" : ["response_time", "thời gian phản hồi", "ms"],
            "hdr_support"   : ["hdr_support", "hỗ trợ hdr", "hdr", "hdr400"],
            "connectivity"  : ["connectivity", "cổng kết nối", "hdmi", "displayport"],
        },
    },
}


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 2 — HELPER UTILITIES
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

def _normalize_key(text: str) -> str:
    """
    Chuẩn hóa chuỗi để so khớp:
    - Chuyển về lowercase
    - Bỏ dấu tiếng Việt (NFD decompose → strip combining chars)
    - Xoá khoảng trắng thừa
    - Thay thế ký tự phân cách về dấu cách
    """
    if not isinstance(text, str):
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    cleaned = re.sub(r"[_\-\./\\]", " ", stripped.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _safe_str(val: Any) -> str:
    """Chuyển giá trị về str an toàn, trả về '' nếu null."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return str(val).strip()


def _extract_number(text: str) -> str:
    """Trích số đầu tiên trong chuỗi (hỗ trợ float)."""
    m = re.search(r"(\d+(?:[.,]\d+)?)", _safe_str(text))
    return m.group(1).replace(",", ".") if m else ""


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 3 — JSON UNPACKER (Mode 1)
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

class _JSONUnpacker:
    """
    Bóc tách thông tin từ cột chứa JSON/Text nén (VD: cột 'specifications').

    Chiến lược:
    1. Parse JSON → dict (nếu thất bại dùng regex fallback).
    2. Flatten toàn bộ nested keys (đệ quy).
    3. Map sang target_col qua alias table (case-insensitive, no-accent).
       ► Vùng cấm META: tuyệt đối không map dữ liệu JSON vào các cột Meta.
       ► Cores/Threads: bắt riêng "số nhân" và "số luồng", gộp thành "6/12".
       ► Giữ nguyên chuỗi gốc: không strip đơn vị, không cắt gọt số.
    """

    # ── Vùng cấm CỨNG ────────────────────────────────────────────────────────
    _HARD_FORBIDDEN: set[str] = {
        "product_name", "sku", "price", "product_url", "shop_name", "category",
    }

    # ── Vùng cấm MỀM ─────────────────────────────────────────────────────────
    _SOFT_FORBIDDEN: set[str] = {"brand"}

    _FORBIDDEN_TARGETS: set[str] = _HARD_FORBIDDEN

    # ── Alias cores / threads ─────────────────────────────────────────────────
    _CORES_ALIASES: frozenset[str] = frozenset({
        "so nhan", "so nhan xu ly", "nhan xu ly", "cores", "core count",
        "so nhan cpu", "nhan", "physical cores", "bo xu ly",
    })
    _THREADS_ALIASES: frozenset[str] = frozenset({
        "so luong", "so luong xu ly", "threads", "thread count",
        "luong xu ly", "logical cores", "so luong nhan logic", "luong",
        "so luong cua cpu",
        "so luong thread",
        "so luong xu li",
    })

    def __init__(self, field_aliases: dict[str, list[str]]):
        self._alias_map: dict[str, str] = {}
        for target, aliases in field_aliases.items():
            if target in self._HARD_FORBIDDEN:
                continue
            for a in aliases:
                norm = _normalize_key(a)
                if norm:
                    self._alias_map[norm] = target

    # ── Public ──────────────────────────────────────────────────────────────
    def unpack_row(self, spec_text: str) -> dict[str, str]:
        """
        Xử lý một ô specifications, trả về dict {target_col: raw_value}.
        Không chứa bất kỳ cột META nào — Meta được ghép ở _run_json_unpacker.
        """
        raw_dict = self._parse_json(spec_text)
        flat     = self._flatten(raw_dict)
        return self._map_to_targets(flat)

    # ── Parse ────────────────────────────────────────────────────────────────
    def _parse_json(self, text: str) -> dict:
        """Thử parse JSON, nếu lỗi fallback sang regex key:value."""
        if not isinstance(text, str) or not text.strip():
            return {}
        for attempt in [text, text.replace("'", '"')]:
            try:
                result = json.loads(attempt)
                if isinstance(result, dict):
                    return result
            except (json.JSONDecodeError, ValueError):
                pass
        pairs = re.findall(
            r'"([^"]+)"\s*:\s*"([^"]*)"'
            r'|"([^"]+)"\s*:\s*([^,}\n]+)',
            text,
        )
        result = {}
        for m in pairs:
            k = m[0] or m[2]
            v = (m[1] or m[3]).strip().strip('"')
            if k:
                result[k] = v
        return result

    # ── Flatten ──────────────────────────────────────────────────────────────
    def _flatten(self, obj: Any, prefix: str = "") -> dict[str, str]:
        """
        Đệ quy flatten dict lồng nhau, giữ nguyên chuỗi value gốc.
        VD: {"Thông tin chung": {"Socket": "AM4"}} → {"Thông tin chung > Socket": "AM4"}
        """
        result = {}
        if isinstance(obj, dict):
            for k, v in obj.items():
                full_key = f"{prefix} > {k}" if prefix else k
                if isinstance(v, (dict, list)):
                    result.update(self._flatten(v, full_key))
                else:
                    result[full_key] = _safe_str(v)
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                result.update(self._flatten(item, f"{prefix}[{i}]"))
        else:
            result[prefix] = _safe_str(obj)
        return result

    # ── Map ──────────────────────────────────────────────────────────────────
    def _map_to_targets(self, flat: dict[str, str]) -> dict[str, str]:
        """
        Map flat dict → {target_col: raw_value}. Áp dụng 3 nguyên tắc:

        [1] VÙNG CẤM META
            Mọi target thuộc _FORBIDDEN_TARGETS bị bỏ qua hoàn toàn.

        [2] GOM CORES / THREADS
            Trước khi map vào alias_map chính, quét từng leaf key:
            • Khớp _CORES_ALIASES   → lưu vào _buf_cores
            • Khớp _THREADS_ALIASES → lưu vào _buf_threads
            Sau khi duyệt xong toàn bộ flat dict:
            • Cả hai có → cores_threads = "<cores_num>/<threads_num>"
            • Chỉ có một → giữ nguyên số đó

        [3] GIỮ NGUYÊN CHUỖI GỐC — ƯU TIÊN CHUỖI NGẮN HƠN  ← ĐÃ SỬA
            Value bóc ra được gán trực tiếp, không qua _normalize_value.
            Nguyên tắc ưu tiên: nếu một target bị map nhiều lần,
            GIỮ VALUE NGẮN HƠN (thông số kỹ thuật thuần thường súc tích).
            VD: "128-bit" (ngắn, đúng) thắng "3 x DisplayPort 1.4a..." (dài, sai).
        """
        found: dict[str, str] = {}

        _buf_cores:   str = ""
        _buf_threads: str = ""

        for raw_key, val in flat.items():
            if not val:
                continue

            leaf = raw_key.split(" > ")[-1]
            norm = _normalize_key(leaf)

            # ── [2] Kiểm tra cores / threads trước alias_map ─────────────────
            is_cores   = norm in self._CORES_ALIASES or any(
                a in norm for a in self._CORES_ALIASES if len(a) >= 8
            )
            is_threads = norm in self._THREADS_ALIASES or any(
                a in norm for a in self._THREADS_ALIASES if len(a) >= 8
            )

            if is_cores and not is_threads:
                candidate = val.strip()
                if candidate and (
                    not _buf_cores
                    or len(candidate) < len(_buf_cores)
                ):
                    _buf_cores = candidate
                continue

            if is_threads and not is_cores:
                candidate = val.strip()
                if candidate and (
                    not _buf_threads
                    or len(candidate) < len(_buf_threads)
                ):
                    _buf_threads = candidate
                continue

            # ── Tra alias_map chính (exact match trước) ──────────────────────
            target = self._alias_map.get(norm)

            # Substring fallback: alias ⊂ norm HOẶC norm ⊂ alias
            if target is None:
                for alias_norm, tgt in self._alias_map.items():
                    if len(alias_norm) >= 3 and (
                        alias_norm in norm or norm in alias_norm
                    ):
                        target = tgt
                        break

            if target is None:
                continue

            # ── [1] Chặn META ────────────────────────────────────────────────
            if target in self._FORBIDDEN_TARGETS:
                continue

            # ── [3] Gán raw value — ƯU TIÊN CHUỖI NGẮN HƠN ─────────────────
            # ĐÃ SỬA: đảo điều kiện từ "len(val) > len(existing)"
            #         thành "chưa có GÌ" HOẶC "val ngắn hơn existing".
            # Lý do: thông số kỹ thuật đúng (vd "128-bit") thường súc tích hơn
            # chuỗi bị map nhầm từ khóa gần đúng (vd "3 x DisplayPort 1.4a...").
            existing = found.get(target, "")
            if not existing or len(val) < len(existing):   # ← ĐÃ SỬA
                found[target] = val

        # ── Gộp cores + threads → cores_threads ─────────────────────────────
        if _buf_cores or _buf_threads:
            c_num = _extract_number(_buf_cores)
            t_num = _extract_number(_buf_threads)
            if c_num and t_num:
                found["cores_threads"] = f"{c_num}/{t_num}"
            elif c_num:
                found["cores_threads"] = c_num
            elif t_num:
                found["cores_threads"] = t_num

        return found


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 4 — SMART COLUMN MAPPER (Mode 2)
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

class _SmartColumnMapper:
    """
    Tự động phát hiện và map cột thô → cột chuẩn qua Fuzzy Matching.

    Thuật toán:
    1. Normalize tên cột nguồn + tên alias target (bỏ dấu, lowercase).
    2. Dùng thefuzz.process.extractOne để tìm cột khớp nhất.
    3. Ngưỡng confidence mặc định = 70 (có thể tuỉnh qua threshold).
    4. Nếu không đạt ngưỡng → bỏ qua (NaN).
    """

    def __init__(self, field_aliases: dict[str, list[str]], threshold: int = 70):
        self._aliases   = field_aliases
        self._threshold = threshold

    def build_mapping(self, source_cols: list[str]) -> dict[str, str]:
        """
        Xây dựng dict {source_col → target_col}.
        Mỗi source_col chỉ được map vào một target_col (1-1).
        """
        norm_source = {_normalize_key(c): c for c in source_cols}
        mapping     = {}
        used_sources: set[str] = set()

        for target, aliases in self._aliases.items():
            candidates = [_normalize_key(a) for a in aliases]

            best_src   = None
            best_score = 0

            for cand in candidates:
                result = fuzz_process.extractOne(
                    cand,
                    list(norm_source.keys()),
                    scorer=fuzz.token_sort_ratio,
                )
                if result and result[1] >= self._threshold:
                    score   = result[1]
                    src_col = norm_source[result[0]]
                    if score > best_score and src_col not in used_sources:
                        best_score = score
                        best_src   = src_col

            if best_src:
                mapping[target]   = best_src
                used_sources.add(best_src)

        return mapping

    def apply_mapping(
        self,
        df_src     : pd.DataFrame,
        mapping    : dict[str, str],
        schema_cols: list[str],
    ) -> pd.DataFrame:
        """Áp dụng mapping lên df_src, trả về DataFrame với đúng schema_cols."""
        out = pd.DataFrame(index=df_src.index)
        for target in schema_cols:
            src_col = mapping.get(target)
            if src_col and src_col in df_src.columns:
                out[target] = df_src[src_col].values
            else:
                out[target] = pd.NA
        return out


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 5 — META EXTRACTOR
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

class _MetaExtractor:
    """
    Trích xuất các cột meta (product_name, sku, price, url, brand,
    shop_name, category) trực tiếp từ DataFrame nguồn.
    """

    META_ALIASES: dict[str, list[str]] = {
        "product_name": ["product_name", "tên sản phẩm", "name"],
        "sku"         : ["sku", "product_code", "part_number", "mã sp", "item_id"],
        "price"       : ["price", "current_price", "giá", "selling_price"],
        "product_url" : ["product_url", "url", "link", "product_link"],
        "brand"       : ["brand", "thương hiệu", "hãng", "manufacturer"],
        "shop_name"   : ["shop_name", "source_shop", "shop", "store"],
        "category"    : ["category", "danh mục", "loại"],
    }

    def extract(self, df_src: pd.DataFrame) -> dict[str, pd.Series]:
        """Trả về dict {meta_col: pd.Series} từ df_src."""
        norm_cols = {_normalize_key(c): c for c in df_src.columns}
        result    = {}
        for target, aliases in self.META_ALIASES.items():
            for alias in aliases:
                norm_alias = _normalize_key(alias)
                if norm_alias in norm_cols:
                    result[target] = df_src[norm_cols[norm_alias]]
                    break
        return result


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 6 — NORMALIZER
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

class _Normalizer:
    """
    Chuẩn hóa dữ liệu sau extraction.

    Nguyên tắc quan trọng:
    ─────────────────────────────────────────────────────────────────────
    • Cột META → GIỮ NGUYÊN 100%.
    • Cột NUMERIC_COLS → ép về float, bóc số đầu tiên từ chuỗi.
    • Cột cores_threads → GIỮ NGUYÊN chuỗi (định dạng "6/12").
    • Cột spec còn lại → strip khoảng trắng, chuẩn hóa chuỗi NaN rỗng.
    ─────────────────────────────────────────────────────────────────────
    """

    META_COLS = set(_META_COLS)

    NUMERIC_COLS = {
        "ram_slots",
        "m2_slots",
        "tbw",
        "radiator_size",
        "ram_clearance",
        "tdp_rating",
    }

    PRICE_COL = "price"

    def normalize_df(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in df.columns:
            if col in self.META_COLS:
                if col == self.PRICE_COL:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                continue
            df[col] = df[col].apply(
                lambda v, _col=col: self._normalize_spec_value(v, _col)
            )
        return df

    def _normalize_spec_value(self, val: Any, col: str) -> Any:
        s = _safe_str(val)
        if not s or s.lower() in ("nan", "none", "null", "n/a", "-", ""):
            return pd.NA

        s = s.strip()

        if col in self.NUMERIC_COLS:
            num_str = _extract_number(s)
            if num_str:
                try:
                    return float(num_str)
                except ValueError:
                    pass

        return s


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 7 — REPORT GENERATOR
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

def _print_report(
    component    : str,
    mode         : str,
    input_path   : str,
    df_out       : pd.DataFrame,
    mapping_log  : dict | None = None,
) -> None:
    """In báo cáo fill rate sau khi chuẩn hóa xong."""
    n_rows      = len(df_out)
    schema_cols = [c for c in df_out.columns if c not in _META_COLS]
    meta_cols   = [c for c in df_out.columns if c in _META_COLS]

    W = 68
    print("\n" + "═" * W)
    print(f"  📋  BÁO CÁO CHUẨN HÓA DỮ LIỆU")
    print(f"  Component : {component}")
    print(f"  Mode      : {mode}")
    print(f"  Input     : {Path(input_path).name}")
    print(f"  Rows      : {n_rows:,}")
    print("═" * W)
    print(f"  {'CỘT':<28} {'FILL RATE':>10}  {'FILLED':>8}  {'MISSING':>8}")
    print("─" * W)

    total_filled = 0
    total_cells  = 0

    for col in df_out.columns:
        filled  = int(df_out[col].notna().sum())
        missing = n_rows - filled
        rate    = (filled / n_rows * 100) if n_rows else 0
        bar_len = int(rate / 5)
        bar     = "█" * bar_len + "░" * (20 - bar_len)
        tag     = "✔" if rate >= 80 else ("⚠" if rate >= 40 else "✗")
        print(f"  {tag} {col:<26} {rate:>8.1f}%  {filled:>8,}  {missing:>8,}  {bar}")
        total_filled += filled
        total_cells  += n_rows

    print("─" * W)
    total_rate = (total_filled / total_cells * 100) if total_cells else 0
    print(f"  {'TỔNG CỘNG':<28} {total_rate:>8.1f}%  "
          f"{total_filled:>8,}  {total_cells - total_filled:>8,}")
    print("═" * W)

    if mapping_log:
        print("\n  📌  COLUMN MAPPING LOG (SMART_COLUMN_MAPPER)")
        print(f"  {'TARGET':<28} {'←  SOURCE COLUMN':<35} {'SCORE'}")
        print("─" * W)
        for target, info in mapping_log.items():
            src       = info.get("source", "— (NaN)")
            score     = info.get("score", "")
            score_str = f"{score:.0f}" if isinstance(score, float) else str(score)
            found     = "✔" if src != "— (NaN)" else "✗"
            print(f"  {found} {target:<28} {src:<35} {score_str}")
        print("═" * W)

    print()


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 8 — MAIN CLASS: ComponentStandardizer
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

class ComponentStandardizer:
    """
    Hệ thống chuẩn hóa dữ liệu tự động cho 9 loại linh kiện PC.

    Parameters
    ----------
    component : str
        Tên loại linh kiện. Hợp lệ:
        "CPU", "Mainboard", "VGA", "RAM", "SSD_HDD",
        "Nguon", "Tan_Nhiet", "Vo_Case", "Man_Hinh"
    fuzzy_threshold : int, default=70
        Ngưỡng điểm fuzzy matching (0–100) cho Mode 2.

    Examples
    --------
    std = ComponentStandardizer("CPU")
    df  = std.run("RAW_Hacom_CPU.csv", mode="JSON_UNPACKER", json_col="specifications")
    df.to_csv("hacom_CPU.csv", index=False)
    """

    VALID_COMPONENTS = list(SCHEMA_REGISTRY.keys())
    VALID_MODES      = ("JSON_UNPACKER", "SMART_COLUMN_MAPPER", "AUTO")

    def __init__(self, component: str, fuzzy_threshold: int = 70):
        component = component.strip().upper().replace(" ", "_")
        if component not in SCHEMA_REGISTRY:
            close = fuzz_process.extractOne(component, self.VALID_COMPONENTS)
            if close and close[1] >= 70:
                component = close[0]
            else:
                raise ValueError(
                    f"Component '{component}' không hợp lệ.\n"
                    f"Hợp lệ: {self.VALID_COMPONENTS}"
                )
        self.component        = component
        self._schema          = SCHEMA_REGISTRY[component]
        self._schema_cols     = self._schema["schema_cols"]
        self._aliases         = self._schema["field_aliases"]
        self._fuzzy_threshold = fuzzy_threshold

        self._json_unpacker  = _JSONUnpacker(self._aliases)
        self._column_mapper  = _SmartColumnMapper(self._aliases, fuzzy_threshold)
        self._meta_extractor = _MetaExtractor()
        self._normalizer     = _Normalizer()

    # ── Public entry point ───────────────────────────────────────────────────
    def run(
        self,
        input_csv : str,
        mode      : str = "AUTO",
        json_col  : str = "specifications",
        output_csv: str | None = None,
        verbose   : bool = True,
    ) -> pd.DataFrame:
        """
        Chạy pipeline chuẩn hóa toàn bộ.

        Parameters
        ----------
        input_csv  : đường dẫn file CSV đầu vào.
        mode       : "JSON_UNPACKER" | "SMART_COLUMN_MAPPER" | "AUTO".
        json_col   : tên cột chứa JSON (chỉ dùng ở Mode 1). Default "specifications".
        output_csv : nếu cung cấp, lưu kết quả ra file này.
        verbose    : in báo cáo fill rate (default True).

        Returns
        -------
        pd.DataFrame với đúng schema của TRAIN_READY.
        """
        mode = mode.upper()
        if mode not in self.VALID_MODES:
            raise ValueError(f"mode phải là một trong: {self.VALID_MODES}")

        df_src = pd.read_csv(input_csv, low_memory=False)
        print(f"\n🔍  Đọc '{Path(input_csv).name}' — {df_src.shape[0]:,} dòng × {df_src.shape[1]} cột")

        if mode == "AUTO":
            mode = self._auto_detect_mode(df_src, json_col)
            print(f"     ↳ Tự động chọn mode: {mode}")

        if mode == "JSON_UNPACKER":
            df_out, mapping_log = self._run_json_unpacker(df_src, json_col)
        else:
            df_out, mapping_log = self._run_smart_mapper(df_src)

        df_out = self._normalizer.normalize_df(df_out)

        for col in self._schema_cols:
            if col not in df_out.columns:
                df_out[col] = pd.NA
        df_out = df_out[self._schema_cols]

        if verbose:
            _print_report(self.component, mode, input_csv, df_out, mapping_log)

        if output_csv:
            df_out.to_csv(output_csv, index=False, encoding="utf-8-sig")
            print(f"💾  Đã lưu: {output_csv}")

        return df_out

    # ── Auto-detect ──────────────────────────────────────────────────────────
    def _auto_detect_mode(self, df: pd.DataFrame, json_col: str) -> str:
        if json_col in df.columns:
            sample = _safe_str(df[json_col].dropna().head(1).values[0] if len(df) else "")
            if sample.strip().startswith("{"):
                return "JSON_UNPACKER"
        return "SMART_COLUMN_MAPPER"

    # ── Mode 1: JSON Unpacker ─────────────────────────────────────────────────
    def _run_json_unpacker(
        self,
        df_src  : pd.DataFrame,
        json_col: str,
    ) -> tuple[pd.DataFrame, dict | None]:
        """
        Bóc tách cột json_col → spec cols + soft-meta (brand).
        Sau đó ghép Meta từ CSV theo nguyên tắc ưu tiên 2 tầng:

        ┌──────────────────────────────────────────────────────────────┐
        │  HARD META (product_name, sku, price, url, shop, category)  │
        │  → Luôn lấy từ CSV, ghi đè vô điều kiện.                   │
        ├──────────────────────────────────────────────────────────────┤
        │  SOFT META (brand)                                          │
        │  → Ưu tiên CSV nếu có giá trị hợp lệ. Fallback JSON nếu    │
        │    CSV không có cột brand hoặc giá trị là NaN.              │
        └──────────────────────────────────────────────────────────────┘
        """
        if json_col not in df_src.columns:
            raise KeyError(
                f"Cột '{json_col}' không tồn tại trong file!\n"
                f"Các cột có sẵn: {df_src.columns.tolist()}"
            )

        print(f"     ↳ [JSON_UNPACKER] Đang bóc tách cột '{json_col}'…")

        unpacked_rows = df_src[json_col].apply(
            lambda x: self._json_unpacker.unpack_row(_safe_str(x))
        )
        df_unpacked = pd.DataFrame(list(unpacked_rows), index=df_src.index)

        meta = self._meta_extractor.extract(df_src)

        hard_cols = self._json_unpacker._HARD_FORBIDDEN
        for meta_col, series in meta.items():
            if meta_col in hard_cols:
                df_unpacked[meta_col] = series.values

        soft_cols = self._json_unpacker._SOFT_FORBIDDEN
        for meta_col in soft_cols:
            csv_series = meta.get(meta_col)
            if csv_series is not None:
                valid = csv_series.notna() & (
                    csv_series.astype(str).str.strip().str.lower()
                    .isin(["", "nan", "none"]) == False
                )
                if valid.any():
                    if meta_col not in df_unpacked.columns:
                        df_unpacked[meta_col] = pd.NA
                    df_unpacked.loc[valid, meta_col] = csv_series[valid].values

        return df_unpacked, None

    # ── Mode 2: Smart Column Mapper ───────────────────────────────────────────
    def _run_smart_mapper(
        self,
        df_src: pd.DataFrame,
    ) -> tuple[pd.DataFrame, dict]:
        print(f"     ↳ [SMART_COLUMN_MAPPER] Đang so khớp {len(df_src.columns)} cột…")

        mapping = self._column_mapper.build_mapping(df_src.columns.tolist())
        df_out  = self._column_mapper.apply_mapping(df_src, mapping, self._schema_cols)

        mapping_log = {}
        for target in self._schema_cols:
            src_col = mapping.get(target)
            if src_col:
                norm_src     = _normalize_key(src_col)
                norm_aliases = [_normalize_key(a) for a in self._aliases.get(target, [])]
                best  = fuzz_process.extractOne(
                    norm_src, norm_aliases, scorer=fuzz.token_sort_ratio
                )
                score = best[1] if best else 0
                mapping_log[target] = {"source": src_col, "score": float(score)}
            else:
                mapping_log[target] = {"source": "— (NaN)", "score": 0}

        return df_out, mapping_log

    # ── Convenience methods ──────────────────────────────────────────────────
    def schema_info(self) -> None:
        """In thông tin schema của component hiện tại."""
        print(f"\n📐  Schema: {self.component}")
        print(f"   Số cột: {len(self._schema_cols)}")
        for col in self._schema_cols:
            aliases = self._aliases.get(col, [])
            print(f"   {col:<28} ← {aliases[:4]}")

    @staticmethod
    def list_components() -> list[str]:
        """Trả về danh sách component hợp lệ."""
        return list(SCHEMA_REGISTRY.keys())


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 9 — BATCH PROCESSOR
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

class BatchStandardizer:
    """
    Chạy ComponentStandardizer cho nhiều cặp (file, component) cùng lúc.

    Example
    -------
    jobs = [
        {"component": "CPU",       "input": "CLEANED_CPU.csv",      "mode": "JSON_UNPACKER"},
        {"component": "Mainboard", "input": "PARSED_Mainboard.csv", "mode": "SMART_COLUMN_MAPPER"},
        {"component": "VGA",       "input": "RAW_VGA.csv",          "mode": "AUTO"},
    ]
    batch = BatchStandardizer(output_dir="OUTPUT/")
    results = batch.run(jobs)
    """

    def __init__(self, output_dir: str = ".", fuzzy_threshold: int = 70):
        self.output_dir      = Path(output_dir)
        self.fuzzy_threshold = fuzzy_threshold
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self, jobs: list[dict]) -> dict[str, pd.DataFrame]:
        """
        Parameters
        ----------
        jobs : list of dict, mỗi dict có keys:
            - component (str) : loại linh kiện
            - input     (str) : đường dẫn file CSV đầu vào
            - mode      (str) : "JSON_UNPACKER" | "SMART_COLUMN_MAPPER" | "AUTO"
            - json_col  (str) : (tuỳ chọn) tên cột JSON, mặc định "specifications"

        Returns
        -------
        dict {component: DataFrame}
        """
        results = {}
        print(f"\n{'='*68}")
        print(f"  🏭  BATCH STANDARDIZER — {len(jobs)} jobs")
        print(f"  Output dir: {self.output_dir}")
        print(f"{'='*68}")

        for i, job in enumerate(jobs, 1):
            comp     = job["component"]
            inp      = job["input"]
            mode     = job.get("mode", "AUTO")
            json_col = job.get("json_col", "specifications")
            out_path = self.output_dir / f"hacom_{comp}.csv"    # ← HACOM

            print(f"\n[{i}/{len(jobs)}] {comp} ← {Path(inp).name}  (mode={mode})")
            try:
                std = ComponentStandardizer(comp, self.fuzzy_threshold)
                df  = std.run(inp, mode=mode, json_col=json_col,
                              output_csv=str(out_path), verbose=True)
                results[comp] = df
                print(f"       ✔  {comp} done → {out_path.name}")
            except Exception as e:
                print(f"       ✗  {comp} FAILED: {e}")
                results[comp] = None

        print(f"\n{'='*68}")
        print("  ✅  Batch hoàn tất!")
        ok   = sum(1 for v in results.values() if v is not None)
        fail = len(results) - ok
        print(f"      Thành công : {ok}   |   Thất bại : {fail}")
        print(f"{'='*68}\n")

        return results


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 10 — SIMPLE API: run_file()
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

def run_file(
    input_path     : str,
    output_dir     : str,
    component      : str,
    mode           : str  = "AUTO",
    json_col       : str  = "specifications",
    fuzzy_threshold: int  = 70,
    verbose        : bool = True,
) -> pd.DataFrame:
    """
    Hàm tiện ích đơn giản nhất — truyền vào đường dẫn file, truyền ra folder.

    Hệ thống tự lo:
      • Tạo folder output nếu chưa tồn tại.
      • Đặt tên file output theo chuẩn: hacom_<COMPONENT>.csv   # ← HACOM
      • Chọn mode xử lý (AUTO phát hiện tự động).

    Parameters
    ----------
    input_path      : str  — Đường dẫn file CSV đầu vào (bắt buộc).
    output_dir      : str  — Thư mục đích để lưu file kết quả (bắt buộc).
    component       : str  — Loại linh kiện. Hợp lệ:
                             CPU | Mainboard | VGA | RAM | SSD_HDD
                             Nguon | Tan_Nhiet | Vo_Case | Man_Hinh
    mode            : str  — "AUTO" (mặc định) | "JSON_UNPACKER" | "SMART_COLUMN_MAPPER"
    json_col        : str  — Tên cột chứa JSON nén. Mặc định "specifications".
    fuzzy_threshold : int  — Ngưỡng fuzzy matching (0–100). Mặc định 70.
    verbose         : bool — In báo cáo fill rate. Mặc định True.

    Returns
    -------
    pd.DataFrame — DataFrame chuẩn hóa với đúng schema TRAIN_READY.

    Examples
    --------
    from component_standardizer import run_file

    df = run_file(
        input_path = r"D:\\DACSM\\07_CLEANED\\CLEANED_CPU.csv",
        output_dir = r"D:\\DACSM\\08_OUTPUT",
        component  = "CPU",
    )
    # → lưu ra D:\\DACSM\\08_OUTPUT\\hacom_CPU.csv
    """
    input_path = Path(input_path)
    output_dir = Path(output_dir)

    if not input_path.exists():
        raise FileNotFoundError(
            f"\n❌  File không tồn tại:\n   {input_path}\n"
            "    Kiểm tra lại đường dẫn input_path."
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    out_filename = f"hacom_{component.upper()}.csv"     # ← HACOM
    output_path  = output_dir / out_filename

    print(f"\n{'━'*68}")
    print(f"  📂  Input  : {input_path}")
    print(f"  📁  Output : {output_path}")
    print(f"  🔧  Mode   : {mode}  |  Component: {component}")
    print(f"{'━'*68}")

    std = ComponentStandardizer(component, fuzzy_threshold=fuzzy_threshold)
    df  = std.run(
        input_csv  = str(input_path),
        mode       = mode,
        json_col   = json_col,
        output_csv = str(output_path),
        verbose    = verbose,
    )

    print(f"\n✅  Xong! Kết quả đã lưu tại:\n   {output_path}\n")
    return df


# =============================================================================
# ════════════════════════════════════════════════════════════════════════════
#  SECTION 11 — CLI (Command Line Interface)
#
#  3 cách dùng:
#
#  [A] BATCH — chạy tất cả 9 linh kiện theo BATCH_JOBS ở đầu file (MẶC ĐỊNH)
#      python component_standardizer.py
#      python component_standardizer.py --batch
#
#  [B] ĐƠN LẺ — chỉ 1 linh kiện với file chỉ định
#      python component_standardizer.py <input_file> <output_dir> <component>
#                                       [--mode AUTO|JSON_UNPACKER|SMART_COLUMN_MAPPER]
#                                       [--json_col specifications]
#                                       [--threshold 70]
#
#  [C] XEM SCHEMA
#      python component_standardizer.py --list
#
#  Ví dụ cụ thể:
#    python hacom_component_standardizer.py --batch
#
#    python hacom_component_standardizer.py ^
#        "D:\DACSM\...\RAW_Hacom_CPU.csv" ^
#        "D:\DACSM\HACOM\linhkien" CPU
#
#    python hacom_component_standardizer.py ^
#        "D:\DACSM\...\RAW_Hacom_VGA.csv" ^
#        "D:\DACSM\HACOM\linhkien" VGA --mode JSON_UNPACKER
# ════════════════════════════════════════════════════════════════════════════
# =============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        prog            = "hacom_component_standardizer.py",
        description     = (
            "Chuẩn hóa file CSV linh kiện PC về schema TRAIN_READY — phiên bản HACOM.\n"
            "Chạy KHÔNG có tham số → tự động batch 9 linh kiện theo BATCH_JOBS."
        ),
        formatter_class = argparse.RawDescriptionHelpFormatter,
        epilog          = """
━━━ CÁCH 1: BATCH (khuyến nghị) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  python hacom_component_standardizer.py
  python hacom_component_standardizer.py --batch
  → Chạy tất cả job trong BATCH_JOBS (đầu file), xuất ra OUTPUT_DIR.
  → Tên file output: hacom_CPU.csv, hacom_VGA.csv, ...

━━━ CÁCH 2: ĐƠN LẺ ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  python hacom_component_standardizer.py <input_file> <output_dir> <component>

  Ví dụ:
    python hacom_component_standardizer.py ^
        "D:\\DACSM\\Phan_Loai_Linh_Kien\\RAW_Hacom_CPU.csv" ^
        "D:\\DACSM\\HACOM\\linhkien" CPU

    python hacom_component_standardizer.py ^
        "D:\\DACSM\\Phan_Loai_Linh_Kien\\RAW_Hacom_VGA.csv" ^
        "D:\\DACSM\\HACOM\\linhkien" VGA --mode JSON_UNPACKER

━━━ CÁCH 3: XEM SCHEMA ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  python hacom_component_standardizer.py --list
        """,
    )

    parser.add_argument(
        "input_path", nargs="?", default=None,
        help="Đường dẫn file CSV đầu vào (chỉ dùng chế độ ĐƠN LẺ).",
    )
    parser.add_argument(
        "output_dir", nargs="?", default=None,
        help="Thư mục lưu kết quả (chỉ dùng chế độ ĐƠN LẺ).",
    )
    parser.add_argument(
        "component", nargs="?", default=None,
        help="Tên linh kiện: CPU | Mainboard | VGA | RAM | SSD_HDD | Nguon | Tan_Nhiet | Vo_Case | Man_Hinh",
    )
    parser.add_argument(
        "--batch", action="store_true",
        help="Chạy batch tất cả 9 linh kiện theo BATCH_JOBS ở đầu file.",
    )
    parser.add_argument(
        "--mode", default="AUTO",
        choices=["AUTO", "JSON_UNPACKER", "SMART_COLUMN_MAPPER"],
        help="Chế độ xử lý (chỉ dùng ĐƠN LẺ). Mặc định: AUTO.",
    )
    parser.add_argument(
        "--json_col", default="specifications",
        help="Tên cột chứa JSON nén (chỉ dùng JSON_UNPACKER). Mặc định: specifications.",
    )
    parser.add_argument(
        "--threshold", type=int, default=70,
        help="Ngưỡng fuzzy matching 0–100 (SMART_COLUMN_MAPPER). Mặc định: 70.",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="In schema tất cả linh kiện rồi thoát.",
    )

    args = parser.parse_args()

    # ── CASE 1: --list ───────────────────────────────────────────────────────
    if args.list:
        print(f"\n{'═'*68}")
        print("  DANH SÁCH LINH KIỆN VÀ SCHEMA CỘT")
        print(f"{'═'*68}")
        for comp, info in SCHEMA_REGISTRY.items():
            spec_cols = [c for c in info["schema_cols"] if c not in _META_COLS]
            print(f"\n  📦  {comp}")
            print(f"       Meta : {_META_COLS}")
            print(f"       Spec : {spec_cols}")
        print(f"\n{'═'*68}\n")
        raise SystemExit(0)

    # ── CASE 2: BATCH ────────────────────────────────────────────────────────
    run_as_batch = args.batch or (
        args.input_path is None
        and args.output_dir is None
        and args.component is None
    )

    if run_as_batch:
        valid_jobs    = [j for j in BATCH_JOBS if os.path.exists(j["input"])]
        missing_files = [j["input"] for j in BATCH_JOBS if not os.path.exists(j["input"])]

        if missing_files:
            print(f"\n⚠  {len(missing_files)} file chưa tồn tại (sẽ bỏ qua):")
            for f in missing_files:
                print(f"   ✗  {f}")

        if not valid_jobs:
            print("\n❌  Không có file nào hợp lệ trong BATCH_JOBS.")
            print("    Kiểm tra lại INPUT_DIR ở đầu file component_standardizer.py")
            raise SystemExit(1)

        print(f"\n▶  Chạy BATCH: {len(valid_jobs)}/{len(BATCH_JOBS)} job hợp lệ")
        print(f"   OUTPUT_DIR = {OUTPUT_DIR}\n")

        batch = BatchStandardizer(output_dir=OUTPUT_DIR)
        batch.run(valid_jobs)
        raise SystemExit(0)

    # ── CASE 3: ĐƠN LẺ ──────────────────────────────────────────────────────
    missing = []
    if not args.input_path: missing.append("input_path")
    if not args.output_dir: missing.append("output_dir")
    if not args.component:  missing.append("component")
    if missing:
        parser.error(
            f"Thiếu tham số: {missing}\n"
            "Dùng --batch để chạy tất cả, hoặc --help để xem hướng dẫn."
        )

    run_file(
        input_path      = args.input_path,
        output_dir      = args.output_dir,
        component       = args.component,
        mode            = args.mode,
        json_col        = args.json_col,
        fuzzy_threshold = args.threshold,
        verbose         = True,
    )