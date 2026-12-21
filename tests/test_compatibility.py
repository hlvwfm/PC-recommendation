from recommendation.compatibility import evaluate, pair_checks
from pipeline.normalization import normalize, spec_fields
from recommendation.power import gpu_chip, gpu_watts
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
