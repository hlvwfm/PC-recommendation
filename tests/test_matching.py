from pipeline.matching import product_keys, same_product
from pipeline.normalization import spec_fields
from pipeline.run_batch import grouped_specs
from recommendation.power import gpu_chip


def same(category,left,right,specs={"ddr":"DDR5"}):
    return bool(set(product_keys(category,left,specs)) & set(product_keys(category,right,specs)))


def test_same_product_is_recognised_across_shop_names():
    assert same("cpu","CPU Intel Core I5-12400F Tray NEW (Up To 4.4Ghz, 6 Nhân 12 Luồng)","Bộ vi xử lý/ CPU Intel Core i5-12400F TRAY (Không box)")
    assert same("cpu","CPU AMD Ryzen 7 7800X3D (8 nhân 16 luồng)","CPU AMD Ryzen 7 7800X3D 4.2GHz 100-100000910WOF")
    assert same("ram","RAM desktop Kingston FURY Beast (2 x 32GB) DDR5 5600MHz (KF556C40BBAK2-64)","Ram PC Kingston Fury Beast RGB 64GB KF556C40BBAK2-64")
    assert same("ssd","SSD Kingston NV2 4TB SNV2S/4000G","Ổ Cứng SSD Kingston NV2 4TB (SNV2S/4000G)")
    assert same("mainboard","Bo mạch chủ MSI MAG X870 TOMAHAWK WIFI (DDR5)","Mainboard MSI MAG X870 TOMAHAWK WIFI DDR5")


def test_similar_products_stay_separate():
    assert not same("cpu","CPU Intel Core i5-12400F","CPU Intel Core i5-12400")
    assert not same("cpu","CPU Intel Core i5-12400F","CPU Intel Core i5-12400F Tray")
    assert not same("cpu","CPU Intel Core i5-12400F","CPU Intel Core i5-12400F - Cũ")
    assert not product_keys("cpu","CPU Intel Core i7 13700K & Core i5 13600K lộ điểm benchmark",{})
    assert not product_keys("cpu","Mini PC ASRock DeskMini X300 (Ryzen 5 5500GT, Ram DDR4, SSD 500GB)",{})
    assert not product_keys("cpu","CPU AMD Ryzen 5 5500: Lựa Chọn Đáng Giá Cho PC Gaming",{})
    assert not same("mainboard","Mainboard MSI MEG Z490 UNIFY","Mainboard MSI MEG Z490 UNIFY-X")
    assert not same("ram","RAM 32GB (2x16GB) DDR5 5600MHz","RAM Laptop 32GB (2x16GB) DDR5 5600MHz")
    assert not same("mainboard","Mainboard ASUS PRIME B760M-A",
                    "Mainboard ASUS PRIME B760M-A WIFI")


def test_group_with_two_versions_or_different_size_is_not_joined():
    assert same_product([({"hacom"},{"capacity_gb":32}),({"phongvu","gearvn"},{"capacity_gb":32}),({"memoryzone"},{})])
    assert not same_product([({"hacom"},{"capacity_gb":32}),({"phongvu"},{"capacity_gb":16})])
    assert not same_product([({"phongvu"},{}),({"nguyencongpc"},{}),({"nguyencongpc"},{})])


def test_specs_follow_most_shops_and_ties_stay_empty():
    rows=[{"specs":{"cores":24},"url":"b"},{"specs":{"cores":24},"url":"c"}]
    assert grouped_specs(rows,{"cores":16},{"cores":"a"})[0]=={"cores":24}
    assert grouped_specs(rows[:1],{"cores":16},{"cores":"a"})==({}, {"cores":"conflict"})
    assert grouped_specs([{"specs":{"power":"1x 8-pin"},"url":"b"}],{"power":"1 x 8-pin"},{"power":"a"})[0]=={"power":"1x 8-pin"}
    assert grouped_specs(rows[:1],{},{})==({"cores":24},{"cores":"b"})


def test_core_count_comes_from_the_product_name():
    cores=lambda name:spec_fields("cpu",name,{"specifications":'{"Số nhân":"8"}'},"")["specs"]["cores"]
    assert cores("CPU Intel Core i7-13700K Up to 5.4GHz 16 cores 24 threads 30MB")==16
    assert cores("CPU Intel Core i7-13700 (16 nhân 24 luồng)")==16 and cores("CPU AMD Ryzen 7 7700X")==8


def test_ram_kit_capacity_is_the_whole_kit():
    capacity=lambda name:spec_fields("ram",name,{},"")["specs"]["capacity_gb"]
    assert capacity("RAM desktop Corsair DOMINATOR (2 x 16GB) DDR5 7200MHz")==32
    assert capacity("RAM G.Skill 64GB (2x32GB) DDR5")==64 and capacity("RAM Kingston 16GB DDR4")==16


def test_trademark_signs_do_not_change_the_model():
    assert all(gpu_chip(f"VGA GeForce RTX{sign} 5060 Ti 16GB")=="5060ti" for sign in ("","™","\u00ad","®"))
    assert same("cpu","CPU AMD RYZEN™ 5 5500 (6 Core/12 Threads)","CPU AMD Ryzen 5 5500")


def test_same_number_from_intel_and_amd_is_not_one_cpu():
    assert not same("cpu","CPU Intel Core i5-7600","CPU AMD Ryzen 5 7600")
    assert same("cpu","CPU AMD Ryzen 5 7600 (3.8 GHz Upto 5.1GHz / 38MB / 6 Cores, 12 Threads / 65W / Socket AM5)",
                "CPU AMD Ryzen 5 7600 (6 nhân 12 luồng - Boost to 5.1 GHz - 32MB - AM5)")
