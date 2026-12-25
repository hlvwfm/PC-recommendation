import pytest

from recommendation.compatibility import evaluate, pair_checks
from pipeline.normalization import normalize, spec_fields
from recommendation.performance import has_graphics
from recommendation.power import gpu_chip, gpu_watts, recommended_psu
from recommendation.service import suitable


def statuses(rows):
    return {r["key"]:r["status"] for r in rows}


def test_pasted_lga1851_case_overrides_retailer_ram_category():
    cpu=spec_fields("cpu","CPU Intel Core Ultra 5 225 (INTEL LGA1851)",{},"")
    board,error=normalize({"product_name":"Bo mạch chủ GIGABYTE H610M-H V2 (DDR4)","category":"RAM",
                           "url":"https://gearvn.com/products/bo-mach-chu-gigabyte-h610m-h-v2-ddr4"}, {})
    assert error is None
    assert board["category"]=="mainboard"
    assert cpu["specs"]["socket"]=="LGA1851"
    assert board["specs"]["socket"]=="LGA1700"
    assert statuses(pair_checks("cpu",cpu["specs"],"mainboard",board["specs"]))["socket"]=="incompatible"


def test_missing_socket_cannot_look_compatible():
    assert statuses(pair_checks("cpu",{},"mainboard",{"socket":"AM4"}))["socket"]=="unknown"


def test_three_mismatches():
    assert statuses(pair_checks("mainboard",{"ddr":"DDR4"},"ram",{"ddr":"DDR5"}))["ddr"]=="incompatible"
    assert statuses(pair_checks("gpu",{"length_mm":340},"case",{"gpu_max_mm":290}))["gpu_length"]=="incompatible"
    assert statuses(pair_checks("mainboard",{"form_factor":"ATX"},"case",{"supported_form_factors":["MATX"]}))["board_case"]=="incompatible"


def test_power_budget_and_incomplete_build():
    cpu={"category":"cpu","price":2_000_000,"quantity":1,"specs":{"tdp_w":125}}
    gpu={"category":"gpu","price":4_000_000,"quantity":1,"specs":{"tdp_w":300}}
    psu={"category":"psu","price":400_000,"quantity":1,"specs":{"wattage":400}}
    build=evaluate([cpu,gpu,psu],5_000_000)
    assert statuses(build["checks"])["psu"]=="incompatible"
    assert statuses(build["checks"])["budget"]=="incompatible"
    assert build["missing"] and build["estimated_psu_w"]==525


def test_optimizer_does_not_treat_accessories_as_components():
    for name, category, specs in (
        ("Bộ ốc Corsair hỗ trợ lắp cho CPU Intel", "cpu", {"socket":"LGA1700"}),
        ("Cáp chuyển VGA to VGA 1.5m", "gpu", {}),
        ("PC GIẢ LẬP XEON E5-2686 V4/X99/512GB SSD/GTX 1070Ti", "gpu", {"vram_gb":512}),
        ("Box di động SSD M.2 PCIe NVMe 10Gbps Orico", "ssd", {"capacity_gb":8192}),
        ("Ổ cứng SSD GLOWAT 128GB mSATA", "ssd", {"capacity_gb":128}),
        ("Nguồn Golden Field Dragon 400W - Demo", "psu", {"wattage":400}),
        ("Phụ Kiện Dây Cable Sleeving 8 Pin VGA Rainbow", "gpu", {}),
        ("Bộ dựng VGA Jonsbo Vertical GPU Holder A50 WHITE (PCI 5.0 175mm)", "gpu", {}),
        ("Card mở rộng ổ cứng SSD M.2 NVME ORICO PDM2", "gpu", {}),
        ("Adapter JEYI SK4 chuyển đổi SSD M.2 PCIe Gen 3 x4 to PCI-E 4x", "ssd", {"capacity_gb":256}),
        ("Hộp ổ cứng ssd nvme m.2 Acer ZL.DCK11.007 - tốc độ 10gbps - tối đa 2tb", "ssd", {"capacity_gb":2000,"interface":"nvme"}),
    ):
        assert not suitable({"name":name,"category":category,"specs":specs})


def test_psu_case_and_gpu_connector_counts():
    gpu={"power_connectors":"2x 8-pin"}
    assert statuses(pair_checks("gpu",gpu,"psu",{"gpu_connectors":"1x 6+2-pin"}))["gpu_power"]=="incompatible"
    assert statuses(pair_checks("gpu",gpu,"psu",{"gpu_connectors":"2x 6+2-pin"}))["gpu_power"]=="compatible"
    assert statuses(pair_checks("gpu",gpu,"psu",{"gpu_connectors":"6+2-pin"}))["gpu_power"]=="unknown"
    assert statuses(pair_checks("psu",{"length_mm":180},"case",{"psu_max_mm":135}))["psu_length"]=="incompatible"


def test_gpu_power_uses_chip_reference_when_tdp_is_missing():
    for name,chip in (("Card màn hình Asus ROG-STRIX-RTX4090-O24G-EVA-02-EDITION 24GB","4090"),
                      ("MSI GeForce RTX 4070 Ti SUPER 16G","4070tisuper"),("VGA ASRock Radeon RX 7600 XT 16GB","7600xt"),
                      ("Sparkle Intel Arc B580 TITAN OC 12GB","b580"),("VGA NVIDIA RTX A4000 16GB",None)):
        assert gpu_chip(name)==chip
    assert gpu_watts({"name":"RTX 4090","specs":{}})==450
    assert gpu_watts({"name":"RTX 4090","specs":{"tdp_w":480}})==480
    assert gpu_watts({"name":"NVIDIA RTX A4000","specs":{}}) is None


def test_reference_scores_rank_cpus_and_gpus():
    from recommendation.performance import performance
    def cpu(name,cores): return {"name":name,"category":"cpu","specs":{"cores":cores}}
    old,mid,top=cpu("Intel Core i3-10105F",4),cpu("Intel Core i5-12400F",6),cpu("AMD Ryzen 7 7800X3D",8)
    xeon=cpu("Intel Xeon E5-2696 v4",22)
    game=lambda x:performance(x,"Gaming AAA")
    assert game(old)<game(mid)<game(top) and game(xeon)<game(mid)
    assert performance(xeon,"Workstation")>performance(top,"Workstation")
    assert performance(top,"Văn phòng")==performance(cpu("Intel Core i5-13400F",10),"Văn phòng")  # văn phòng không cần CPU mạnh hơn mức đủ dùng
    gpu=lambda name:performance({"name":name,"category":"gpu","specs":{}},"Gaming AAA")
    assert gpu("RTX 3060 12GB")<gpu("RTX 4070 SUPER")<gpu("RTX 4090")


def test_bios_ram_and_psu_rules_use_known_standards():
    cpu=lambda name:{"category":"cpu","name":name,"price":1,"quantity":1,"specs":{"socket":"LGA1700"}}
    board={"category":"mainboard","name":"B760","price":1,"quantity":1,"specs":{"socket":"LGA1700","chipset":"B760","ddr":"DDR5","ram_slots":2}}
    ram={"category":"ram","name":"RAM Kingston Fury 32GB (2x16GB) DDR5","price":1,"quantity":1,"specs":{"ddr":"DDR5","capacity_gb":32,"modules":2}}
    checks=lambda name:statuses(evaluate([cpu(name),board,ram],None)["checks"])
    assert checks("Intel Core i5-13400F")["bios"]=="compatible"
    assert checks("Intel Core i5-14400F")["bios"]=="warning"
    assert checks("Intel Core i5-13400F")["ram_capacity"]=="compatible"
    assert checks("Intel Core i5-13400F")["desktop_memory"]=="compatible"
    assert statuses(pair_checks("psu",{"form_factor":"ATX"},"case",{"case_size":"mid"}))["psu_case"]=="compatible"
    assert statuses(pair_checks("psu",{"form_factor":"SFX"},"case",{"case_size":"mini"}))["psu_case"]=="unknown"
    assert not suitable({"name":"RAM Kingston DDR4 ECC 16GB 2400","category":"ram","specs":{"ddr":"DDR4","capacity_gb":16}})


def test_sixteen_pin_gpu_power_and_adapter():
    gpu={"power_connectors":"1x 16-pin (ATX 3.1 PSU đề xuất)"}
    native={"gpu_connectors":"1 x 16-pin + 4 x 8-pin"}
    assert statuses(pair_checks("gpu",gpu,"psu",native,gpu_w=450))["gpu_power"]=="compatible"
    # Không có đầu 16 chân: cáp chuyển cần ceil(W/150) đầu 8 chân.
    two={"gpu_connectors":"2 x 8-pin"}
    assert statuses(pair_checks("gpu",gpu,"psu",two,gpu_w=220))["gpu_power"]=="compatible"
    assert statuses(pair_checks("gpu",gpu,"psu",two,gpu_w=320))["gpu_power"]=="incompatible"
    assert statuses(pair_checks("gpu",gpu,"psu",{"gpu_connectors":"4 x 8-pin"}))["gpu_power"]=="compatible"
    assert statuses(pair_checks("gpu",{"power_connectors":"Không nguồn phụ"},"psu",{}))["gpu_power"]=="compatible"
    assert statuses(pair_checks("gpu",{"power_connectors":"8+8-pin"},"psu",{"gpu_connectors":"1 x 8-pin"}))["gpu_power"]=="incompatible"


def test_psu_length_and_radiator_rules():
    atx={"form_factor":"ATX","length_mm":140}
    assert statuses(pair_checks("psu",atx,"case",{"case_size":"mid"}))["psu_length"]=="compatible"
    assert statuses(pair_checks("psu",{**atx,"length_mm":180},"case",{"case_size":"mid"}))["psu_length"]=="unknown"
    assert statuses(pair_checks("cooler",{"radiator_mm":240},"case",{"radiator_support":"Trên: Lên đến 360mm"}))["radiator"]=="compatible"
    assert statuses(pair_checks("cooler",{"radiator_mm":280},"case",{"radiator_support":"Trước 360mm / Sau 120mm"}))["radiator"]=="incompatible"


def test_size_and_connector_parsing():
    from pipeline.normalization import cooler_height, gpu_length, limit_mm, pcie_connectors, psu_size
    assert gpu_length("29.4 x 11.2 cm")==294 and gpu_length("308 x 123 x 52 mm")==308
    assert psu_size("120 mm | ATX | 150 x 86 x 140 mm")==("ATX",140) and psu_size("16 x 15 x8.6 Centimeter")==("ATX",160)
    assert limit_mm("50.5 x 23 x 48 Cm",120,300) is None and limit_mm("380mm / 400mm",150,500)==380
    assert cooler_height("124×72×150mm (L×W×H)")==150 and cooler_height("125 x 135 x 155 mm") is None
    assert pcie_connectors("1 x 24-pin Main, 2 x 8-pin (4+4) EPS, 4 x 8-pin (6+2) PCIE, 1 x 16-pin (12+4) PCIE")=="1 x 16-pin + 4 x 8-pin"
    assert pcie_connectors("MB 24/20 chân x1 CPU 4 + 4 chân x1 PCI-E 6 + 2 chân x2 SATA x5")=="2 x 8-pin"
    assert pcie_connectors("Đầu kết nối ATX 24-Pin: 1 Đầu nối 4 + 4 pin EPS: 1 Đầu kết nối PCI-e 6+2 Pin: 2")=="2 x 8-pin"
    assert pcie_connectors("Đầu nối PCIe 2 x 8/6 chân (500mm / 150mm) 6 x đầu nối SATA")=="2 x 8-pin"
    assert pcie_connectors("1 x 24-pin, 6 x SATA") is None


@pytest.mark.parametrize("cpu,sockets,expected",[
    ("LGA1851",["AM4","LGA1700"],"compatible"),("LGA1851",["AM5","LGA1851"],"compatible"),
    ("LGA1700",["AM4","LGA1200"],"incompatible"),("LGA1851",["AM4","LGA1200"],"incompatible"),("LGA1200",["AM4","LGA1700"],"incompatible"),
    ("AM5",["LGA1700","LGA1851"],"unknown"),("LGA1700",["AM4","AM5"],"unknown"),
    ("AM5",["AM4","LGA1700"],"incompatible"),("LGA1700",["SP3","TR4"],"incompatible"),("LGA1700",None,"unknown")])
def test_cooler_sockets(cpu,sockets,expected):
    rule,=pair_checks("cpu",{"socket":cpu},"cooler",{"sockets":sockets})
    assert (rule["key"],rule["status"])==("cooler_socket",expected)


def test_cooler_bound_and_atx_board_case():
    case={"cooler_max_mm":150,"supported_form_factors":["ATX","MATX"]}
    assert statuses(pair_checks("cooler",{"height_max_mm":132},"case",case))["cooler_height"]=="compatible"
    assert statuses(pair_checks("cooler",{"height_max_mm":160},"case",case))["cooler_height"]=="unknown"
    assert statuses(pair_checks("cooler",{"height_mm":160},"case",case))["cooler_height"]=="incompatible"
    assert statuses(pair_checks("psu",{"form_factor":"ATX"},"case",case))["psu_case"]=="compatible"
    assert statuses(pair_checks("psu",{"form_factor":"ATX"},"case",{"supported_form_factors":["MATX"]}))["psu_case"]=="unknown"
    from pipeline.normalization import case_limit, cooler_bound
    assert case_limit("back 8cm and slide a 12cm fans (option)",40,220,"cooler") is None
    assert case_limit("chiều cao tản nhiệt cpu tối đa 163 mm chiều dài gpu tối đa 400 mm",40,220,"tan nhiet cpu")==163
    assert cooler_bound("92 x 62 x 132 mm")==132 and cooler_bound("120×120×25mm") is None


def test_hot_cpu_needs_a_strong_cooler():
    from recommendation.compatibility import cooling_rule
    from recommendation.power import cpu_watts
    from pipeline.normalization import radiator_size
    cool=lambda name,**specs: cooling_rule({"name":name,"specs":{}},{"specs":specs})["status"]
    assert cool("CPU Intel Core i5-12400F",sockets=["LGA1700"])=="compatible"
    assert cool("CPU Intel Core i9-14900K",height_max_mm=132)=="warning" and cool("CPU Intel Core i9-14900K")=="unknown"
    assert cool("CPU Intel Core i9-14900K",radiator_mm=360)=="compatible"
    assert cool("CPU AMD Ryzen 7 9800X3D",height_mm=132)=="warning" and cool("CPU AMD Ryzen 7 9800X3D",height_mm=155)=="compatible"
    watts=lambda name: cpu_watts({"name":name,"specs":{}})
    assert [watts("CPU Intel Core "+x) for x in ("i9 13900F","i7-14700F TRAY","i7-12700F","i9-13900KF","i7-11700F","Ultra 7-265F","i5-13400F")]==[219,219,180,253,224,182,125]
    assert watts("CPU AMD Ryzen 9 5900X")==142 and watts("CPU AMD Ryzen 7 7800X3D")==162 and watts("CPU AMD Ryzen 5 7600X")==125
    assert radiator_size("Tản nhiệt nước Deepcool LT360 WH","402 x 120 x 27 mm")==360
    assert radiator_size("Tản nhiệt nước AIO","394 x 119 x 27 mm")==360 and radiator_size("Tản nhiệt nước AIO","277 x 119")==240
    assert radiator_size("Tản nhiệt nước H100i","")is None


def test_m2_slots_listed_one_by_one_are_added():
    from pipeline.normalization import m2_column, m2_count
    assert m2_count("1x M.2_1 2280 PCIe 5.0 x4 (CPU) 1x M.2_2 2280 PCIe 4.0 x4 (Chipset) 1x M.2_3 2280 PCIe 4.0 x4 4x SATA 6Gb/s")==3
    assert m2_count("1x M.2 2280 PCIe 4.0 x4 (CPU) 1x M.2_2 2242/2260/2280 PCIe 4.0 x4 / SATA (Chipset) 4 x SATA 6Gbps")==2
    assert m2_count("4 x SATA 3 6Gb/s, 5 x M.2 NVMe, 1 x M.2 SATA/NVMe")==6
    assert m2_count("1 x Blazing M.2 Socket, 1 x Hyper M.2 Socket, 1 x M.2 Socket, 4 x SATA3 6.0 Gb/s")==3
    assert m2_count("Supports 2 x M.2 slots and 4 x SATA 6Gb/s ports Total supports 2 x M.2 slots M.2_1 slot (Key M) M.2_2 slot (Key M)")==2
    assert m2_count("4 x M.2 1 x M2 2280/2260 PCIe 5 x 4 2 x M.2 2280/2260 PCIe 4 x 4 1 x M.2 22110/2280 PCIe 4 x 4")==4
    assert m2_count("6x M.2 M.2_1 Source (From CPU) M.2_2 Source (From CPU)")==6
    assert m2_count("2x SATA3 1x M.2 2230 Key E WiFi+BT Card 1x M.2 2230/2280 slot for solid-state drive")==1
    assert m2_count("4 x SATA 3 6Gb/s") is None and m2_count("PCIe 4.0 x4, SATA") is None
    assert m2_column("2.0")==2 and m2_column("4 khe | CPU")==4 and m2_column("M.2 NVMe") is None and m2_column("11.0") is None
    # Mô tả của cửa hàng được ưu tiên hơn cột số khe của dữ liệu cũ.
    row={"m2_slots":"1.0","specifications":'{"Lưu trữ mở rộng":"1x M.2_1 2280 (CPU) 1x M.2_2 2280 (Chipset)"}'}
    board=spec_fields("mainboard","Mainboard MSI B760M GAMING PLUS WIFI DDR4",row,"")["specs"]
    assert board["m2_slots"]==2
    assert statuses(pair_checks("mainboard",board,"ssd",{"interface":"nvme"},2))["storage_ssd"]=="compatible"


def full_build():
    specs={"cpu":("CPU Intel Core i5-12400F",{"socket":"LGA1700"}),
           "mainboard":("Mainboard B660M",{"socket":"LGA1700","chipset":"B660","ddr":"DDR4","form_factor":"MATX","ram_slots":2,"max_ram_gb":64,"m2_slots":1}),
           "ram":("RAM 16GB DDR4",{"ddr":"DDR4","capacity_gb":16,"modules":2}),
           "gpu":("VGA RTX 4060 8GB",{"vram_gb":8,"length_mm":240,"power_connectors":"1x 8-pin"}),
           "ssd":("SSD NVMe 500GB",{"capacity_gb":500,"interface":"nvme"}),
           "psu":("Nguồn 550W",{"wattage":550,"form_factor":"ATX","length_mm":140,"gpu_connectors":"2 x 8-pin"}),
           "case":("Vỏ case",{"supported_form_factors":["ATX","MATX"],"gpu_max_mm":330,"cooler_max_mm":160}),
           "cooler":("Tản nhiệt khí",{"sockets":["LGA1700"],"height_mm":155})}
    return {key:{"category":key,"name":name,"price":1_000_000,"quantity":1,"specs":values} for key,(name,values) in specs.items()}


def test_over_budget_is_not_incompatible():
    build=full_build()
    def check(budget):
        result=evaluate(list(build.values()),budget)
        return result["status"],statuses(result["checks"])["budget"],result["remaining"]
    assert check(8_000_000)==("compatible","compatible",0)
    assert check(7_999_999)==("compatible","incompatible",-1)
    build["case"]["price"]=None
    assert check(7_000_000)==("compatible","unknown",None)
    assert check(6_999_999)==("compatible","incompatible",None)
    build["ram"]["specs"]["ddr"]="DDR5"
    assert check(6_999_999)[0]==check(100_000_000)[0]=="incompatible"


def bios(cpu,chip):
    specs={"socket":"X"}
    checks=evaluate([{"category":"cpu","name":cpu,"price":1,"quantity":1,"specs":specs},
                     {"category":"mainboard","name":"Bo mạch","price":1,"quantity":1,"specs":{**specs,"chipset":chip}}],None)["checks"]
    return next(x for x in checks if x["key"]=="bios")


@pytest.mark.parametrize("cpus,chips",[
    (("CPU Intel Core i5-11400F","CPU Intel® Core™ i7 11700K"),("H410","B460","Intel H410")),
    (("CPU AMD Ryzen 5 1600","CPU AMD Ryzen™ 7 2700X","CPU AMD Ryzen 3 3200G","CPU AMD Ryzen 5 PRO 3400GE"),("A520","B550","AMD B550")),
    (("CPU Intel Core i5-6500","CPU Intel Core i7-7700K"),("H310","B360","B365","Z370","Z390"))])
def test_doubtful_cpu_and_chipset_pairs_ask_for_the_cpu_list(cpus,chips):
    for cpu in cpus:
        for chip in chips:
            rule=bios(cpu,chip)
            assert rule["status"]=="unknown",(cpu,chip)
            assert f"Chipset {chip.split()[-1]} có thể không hỗ trợ" in rule["message"] and "danh sách CPU" in rule["message"]


def test_other_cpu_and_chipset_pairs_keep_their_result():
    for cpu,chip,status in (("CPU Intel Core i5-12400F","B660","compatible"),("CPU AMD Ryzen 5 5600","B550","warning"),
                            ("CPU AMD Ryzen 5 3600","B550","compatible"),("CPU Intel Core i5-11400F","Z490","warning"),
                            ("CPU Intel Core i5-11400F","H510","compatible"),("CPU Intel Core i5-10400F","H410","compatible"),
                            ("CPU AMD Ryzen 5 2600","B450","compatible"),("CPU Intel Core i5-8400","B360","compatible")):
        assert bios(cpu,chip)["status"]==status,(cpu,chip)


def test_sata3_is_read_as_sata_but_msata_is_not():
    read=lambda name:spec_fields("ssd",name,{},"")["specs"].get("interface")
    assert [read(f"Ổ cứng SSD AGI 256GB {x}") for x in ("2.5 inch SATA3","SATA III","SATAIII","SATA 3","M.2 NVMe SATA3","mSATA")]==["sata","sata","sata","sata","nvme",None]


@pytest.mark.parametrize("name,socket,expected",[
    ("CPU Intel Core i5-13400F (up to 4.6Ghz)","LGA1700",False),("CPU Intel Core i5-13400 TRAY NEW","LGA1700",True),
    ("CPU Intel Core i5-14600KF (Tray)","LGA1700",False),("CPU Intel Core I9-12900KS (5.20 GHz)","LGA1700",True),
    ("CPU Intel Core I7 8086K 4.0 Ghz","LGA1151",True),("CPU Intel Core I9-9900X (3.5GHz)","LGA2066",False),
    ("CPU Intel Core Ultra 7-265 (20 nhân)","LGA1851",True),("CPU Intel Core Ultra 5 225F (UP TO 4.9Ghz)","LGA1851",False),
    ("CPU Intel Pentium Gold G6405 (2 Nhân)","LGA1200",True),("CPU Intel Xeon E5-2680v3","LGA2011",False),
    ("CPU AMD Ryzen 5 4500 (3.6 GHz)","AM4",False),("CPU AMD Ryzen 5 PRO 4650G Up to 4.2GHz","AM4",True),("CPU AMD Ryzen 5 5500GT","AM4",True),
    ("CPU AMD Ryzen 5 7600 (3.8 GHz)","AM5",True),("CPU AMD Ryzen 9 9950X3D2 Dual Edition","AM5",True),("CPU AMD Ryzen Ryzen 5 7500F","AM5",False),
    ("CPU AMD Ryzen Ryzen 5 8700F (4.1 GHz)","AM5",False),("CPU AMD Ryzen 7 8700G","AM5",True),("CPU AMD Ryzen Threadripper 7960X","STR5",False),
    ("Bộ vi xử lý AMD Athlon 3000G / 3.5GHz","AM4",True),("CPU Intel Core i5-12400",None,False)])
def test_built_in_graphics_by_model_name(name,socket,expected):
    assert has_graphics({"name":name,"specs":{"socket":socket}}) is expected


def test_recommended_power_supply_is_a_warning():
    def rule(watts):
        parts=[{"category":"cpu","name":"CPU Intel Core i5-12400F","price":1,"quantity":1,"specs":{}},{"category":"gpu","name":"VGA RTX 4070 12GB","price":1,"quantity":1,"specs":{}},
               {"category":"psu","name":"Nguồn","price":1,"quantity":1,"specs":{"wattage":watts}}]
        return {x["key"]:x["status"] for x in evaluate(parts,None)["checks"]}
    assert rule(650)["psu_recommended"]=="compatible" and rule(550)["psu_recommended"]=="warning"
    assert rule(400)["psu"]=="incompatible" and "psu_recommended" not in rule(400)
    assert [recommended_psu({"name":f"VGA RTX 3050 {gb}GB","specs":{"vram_gb":gb}}) for gb in (6,8)]==[450,550]
