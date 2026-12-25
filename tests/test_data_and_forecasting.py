import json
from datetime import date,datetime,timedelta

import numpy as np
import pandas as pd
import pytest
from pipeline.normalization import excluded_product, money, normalize, safe_url, spec_fields
from pipeline.extract import json_ld_product, microdata_offer, product_price, unpriced
from ml.forecast import METHODS, daily, evaluate, fill, forecast_points, replay, split


def test_money_unknown_and_decimal_table():
    assert money("1.550.000 ₫")==1_550_000
    assert money("4990000.0")==4_990_000
    assert money("0") is None
    assert money("Liên hệ") is None
    assert safe_url("javascript:alert(1)")==""
    assert spec_fields("cpu","Xeon E5-2680 v4",{},"")["specs"].get("socket") is None


def test_import_dates_are_local_and_not_in_the_future():
    def imported(date_text):
        return normalize({"product_name":"SSD Samsung 990 Pro 1TB","url":"https://hacom.vn/ssd","price":"2000000","updated_at":date_text},{})
    zoned="2026-12-20T10:00:00+07:00"
    assert imported(zoned)[0]["observed_at"]==datetime.fromisoformat(zoned).astimezone().replace(tzinfo=None)
    assert imported("2026-12-20 10:00:00")[0]["observed_at"]==datetime(2026,12,20,10)
    assert imported((datetime.now()+timedelta(days=1)).isoformat())==(None,"future_date")
    # Trên Windows, đổi múi giờ của ngày quá cũ gây OSError.
    old=imported("1900-01-01T00:00:00+07:00")[0]["observed_at"]
    assert old is None or old.tzinfo is None
    assert imported("abc")[0]["observed_at"] is None


def test_json_ld_graph_product():
    item=json_ld_product('<script type="application/ld+json">{"@graph":[{"@type":"Product","name":"GPU"}]}</script>')
    assert item["name"]=="GPU"


def test_live_price_requires_a_single_vnd_offer():
    url = "https://gearvn.com/products/test-model"
    offer = {"@type": "Offer", "url": url, "price": "4090000", "priceCurrency": "VND",
             "priceSpecification": {"price": 4_990_000, "priceCurrency": "VND",
                                    "priceType": "https://schema.org/StrikethroughPrice"}}
    variant = {**offer, "url": url + "?variant=2", "price": 4_590_000}
    assert product_price({"offers": [variant, offer]}, url) == (offer, 4_090_000, 4_990_000)
    assert product_price({"offers": [offer, offer]}, url) is None
    assert product_price({"offers": {**offer, "priceCurrency": "USD"}}, url) is None
    assert product_price({"offers": {**offer, "@type": "AggregateOffer"}}, url) is None


def price_table(rows):
    return pd.DataFrame(rows,columns=[date(2026,1,1)+timedelta(days=i) for i in range(len(rows[0]))],dtype=float)


def test_forecast_methods_are_compared_on_all_products():
    # 40 sản phẩm giữ giá, 10 sản phẩm đổi giá một lần: giữ nguyên giá phải thắng.
    steps=[[3_000_000]*(10+3*i)+[3_300_000]*(50-3*i) for i in range(10)]
    prices=price_table([[1_000_000]*60]*40+steps)
    report=evaluate(prices)
    assert {r["method"] for r in report["horizons"].values()}=={"Naive"}
    assert report["horizons"]["7"]["groups"]["steady"]["changed_share"]<report["horizons"]["30"]["groups"]["steady"]["changed_share"]
    # Giá đi theo tuần: phương pháp theo tuần phải thắng.
    weekly=evaluate(price_table([[1_000_000+(i+k)%7*50_000 for i in range(80)] for k in range(20)]))
    assert weekly["horizons"]["30"]["method"]=="Seasonal Naive"
    assert evaluate(prices.iloc[:,:45]) is None and evaluate(pd.DataFrame()) is None
    # Sản phẩm thiếu vài ngày vẫn có dự báo, sản phẩm có quá ít ngày thì không.
    points=[{"date":day,"price":int(price)} for day,price in prices.iloc[-1].items()]
    data=forecast_points(points[:20]+points[23:],report)
    assert data["price_changed"] and [p["horizon"] for p in data["predictions"]]==list(range(1,31))
    assert all(p["price"]==3_300_000 and p["lower"]<=p["price"]<=p["upper"] for p in data["predictions"])
    assert forecast_points(points[:13],report) is None and forecast_points(points[:45],report) is None


def test_forecast_uses_nothing_after_the_origin_and_skips_incomplete_days():
    random=np.random.default_rng(1)
    prices=price_table(random.integers(10,20,(30,60))*100_000)
    prices.iloc[:10,40]=np.nan
    table=daily(prices)
    chosen_on,final_on=split(table.notna().to_numpy(),7)
    assert all(40 not in pair[:2] for pair in chosen_on+final_on)
    assert max(target for _,target,_ in chosen_on)<min(target for _,target,_ in final_on)
    origin=final_on[0][0]
    later=table.copy()
    later.iloc[:,origin+1:]=9_000_000
    before,after=(replay(fill(t),final_on[:1],7)[1] for t in (table,later))
    assert all((before[name]==after[name]).all() for name in METHODS)


def test_microdata_price_and_zero_price():
    html='<h1>RAM 16GB</h1><meta itemprop="priceCurrency" content="VND"/><meta itemprop="price" content="1650000"/><link itemprop="availability" href="http://schema.org/InStock"/>'
    name,offer=microdata_offer(html)
    assert name=="RAM 16GB" and product_price({"offers":offer},"x")[1]==1_650_000
    assert microdata_offer("<h1>RAM</h1>") is None
    assert unpriced({"priceCurrency":"VND","price":"0"})
    assert not unpriced({"priceCurrency":"VND","price":"1650000"}) and not unpriced({"price":0})


# Chép nguyên văn từ dữ liệu HACOM.
X870_TOMAHAWK={
    "ram_slots":"3.0",
    "Bộ nhớ":"4x DDR5 UDIMM, Dung lượng bộ nhớ tối đa 256GBHỗ trợ bộ nhớ DDR5 8400+(OC)/ 8200+(OC)/ 8000+(OC)/ 7800(OC)/ 7600(OC)/ 7400(OC)/ 7200(OC)/ 7000(OC)/ 6800(OC)/ 6600(OC)/ 6400(OC)/ 6200(OC)/ 6000(OC)/ 5800(OC)/ 5600(JEDEC)/ 5400(JEDEC)/ 5200(JEDEC)/ 5000(JEDEC)/ 4800(JEDEC) MT/giâyBộ xử lý Ryzen™ 9000 Series tối đa. tần số ép xung:• 1DPC 1R Tốc độ tối đa lên đến 8400+ MT/giây• 1DPC 2R Tốc độ tối đa lên đến 6400+ MT/giây• 2DPC 1R Tốc độ tối đa lên đến 6400+ MT/giây• 2DPC 2R Tốc độ tối đa lên đến 4800+ MT/giây Hỗ trợ AMD POR Speed \u200b\u200bvà JEDEC SpeedHỗ trợ ép xung bộ nhớ và AMD EXPO™Hỗ trợ chế độ kênh đôiHỗ trợ bộ nhớ không phải ECC, không đệmChỉ hỗ trợ CUDIMM, chế độ bỏ qua Trình điều khiển đồng hồ* * Hỗ trợ CUDIMM và tần số khởi động POR có thể khác nhau tùy theo dòng CPU, với khả năng ép xung thủ công sau khi khởi động. Một số CPU có thể không khởi động được, nhưng các bản cập nhật BIOS trong tương lai sẽ cải thiện khả năng tương thích.• Các khe cắm DIMM trên bo mạch chủ này có chốt hai mặt.• Khả năng tương thích bộ nhớ và tốc độ được hỗ trợ có thể khác nhau tùy thuộc vào cấu hình CPU và bộ nhớ. Để biết thông tin chi tiết, vui lòng tham khảo Danh sách tương thích bộ nhớ có trên trang Hỗ trợ của sản phẩm hoặc truy cập https://www.msi.com/support/.",
    "Slot":"3x khe cắm PCI-E x16PCI_E1 Gen PCIe 5.0 hỗ trợ tối đa x16 (Từ CPU)PCI_E2 Gen PCIe 3.0 hỗ trợ tối đa x1 (Từ Chipset)PCI_E3 Gen PCIe 4.0 hỗ trợ tối đa x4 (Từ Chipset) Khe cắm PCI_E1• Hỗ trợ PCIe 5.0 x16 (Dành cho bộ xử lý Ryzen™ 9000/7000 Series)• Hỗ trợ PCIe 4.0 x8 (Dành cho bộ xử lý Ryzen™ 8700/8600/8400 Series)• Hỗ trợ PCIe 4.0 x4 (Dành cho bộ xử lý Ryzen™ 8500/8300 Series) *Khe cắm PCI_E3 sẽ chạy ở tốc độ x2 khi lắp thiết bị vào khe cắm M2_3. Bạn có thể chuyển khe cắm PCI_E3 sang x4 trong BIOS, nhưng thao tác này sẽ vô hiệu hóa khe cắm M2_3"}
FAN_LIST="h55, h60, h75, h80i, h90, h100i, h105, h110i, h115i, h150i"


@pytest.mark.parametrize("category,name,shop,key,expected",[
    ("cpu","CPU Intel Core i5-14600K Up to 5.3GHz 14 cores 20 threads 24MB",{"socket":"LGA1851"},"socket","LGA1700"),
    ("cpu","CPU AMD Ryzen 7 7800X3D TRAY NEW (4,2 GHz Boost 5,0 GHz | 8 Cores / 16 Threads | 96 MB Cache| PCIe 5.0)",{},"socket","AM5"),
    ("cpu","Bộ vi xử lý/ CPU Intel Cascade Lake Core i9-10900X Processor (19.25M Cache, up to 4.5GHz)",{},"socket",None),
    ("cpu","CPU Intel Core I9-10980XE Cascade Lake-X",{"socket":"fclga2066"},"socket","LGA2066"),
    ("cpu","CPU AMD Ryzen Threadripper Pro 7975WX",{},"socket",None),
    ("psu","Nguồn Máy Tính NZXT C850W Gold",{"wattage":"80 plus gold 20% tải: 87%, 50% tải: 90%, 100% tải: 87% @ 115vac"},"wattage",850),
    ("psu","Nguồn Máy Tính CORSAIR RM850E ATX 3.0 (80 Plus Gold /Màu Đen/ Full Modular)",{"wattage":": 80 plus gold"},"wattage",850),
    ("psu","Nguồn Cooler Master MWE 750 BRONZE V3 230V",{"wattage":"100 - 150 giây"},"wattage",750),
    ("psu","Nguồn Máy Tính KENOO ATX450F - (Fan 12)",{"wattage":"<450w"},"wattage",None),
    ("ram","RAM PC Acer UD200 16GB 4800MHz DDR5 UDIMM BL.9BWWA.420",{"kit_type":"Intel XMP 3.0 AMD EXPO"},"modules",None),
    ("ram","RAM 16GB DDR4",{"kit_type":"XMP 2.0"},"modules",None),
    ("ram","RAM 32GB (16GBx2) DDR5",{},"modules",2),
    ("ram","RAM 32GB (16GBx2) DDR5",{},"capacity_gb",32),
    ("mainboard","Mainboard MSI MAG X870 TOMAHAWK WIFI",X870_TOMAHAWK,"ram_slots",4),
    ("mainboard","Mainboard B760M",{"ram_slots":"2 x khe cắm pcie"},"ram_slots",None),
    ("mainboard","Mainboard B760M",{"ram_slots":"2 x khe cắm pcie","Số khe RAM":"4 khe"},"ram_slots",4),
    ("mainboard","Mainboard B460M",{"Bộ nhớ":"DDR4 DIMM"},"ram_slots",None),
    ("mainboard","Mainboard B460M",{"Bộ nhớ":"4 x ổ cắm DDR4 DIMM"},"ram_slots",4),
    ("case","Vỏ Case Corsair ICUE 4000D RGB Airflow, Black (CC-9011240-WW)",{"cpu_cooler_height_max":FAN_LIST,"Chiều cao bộ làm mát CPU tối đa":"170 mm"},"cooler_max_mm",170),
    ("case","Vỏ Case Corsair ICUE 4000D RGB Airflow True White (CC-9011241-WW)",{"cpu_cooler_height_max":FAN_LIST},"cooler_max_mm",None),
    ("case","Vỏ Case NZXT H5 Flow White (CC-H51FW-01)",{"cpu_cooler_height_max":"45mm"},"cooler_max_mm",None),
    ("case","Thùng máy/ Case Cooler Master MasterBox NR200P Max (NR200P-MCNN85-SL0)",{"cpu_cooler_height_max":"67 mm"},"cooler_max_mm",67),
])
def test_specs_from_real_shop_text(category,name,shop,key,expected):
    assert spec_fields(category,name,{"specifications":json.dumps(shop)},"")["specs"].get(key)==expected


def test_cooler_socket_list_names_lga_only_once():
    found=spec_fields("cooler","Tản nhiệt khí",{"socket_support":"LGA 1851 / 1700 / 1200 / 115x"},"")["specs"]["sockets"]
    assert {"LGA1851","LGA1700","LGA1200","LGA1151"}<=set(found)


@pytest.mark.parametrize("name,excluded",[("Máy bộ Dell Optiplex",True),("Quạt thùng máy Xigmatek",True),("Giá treo màn hình NB F80",True),
                                          ("Fan CPU Noctua NH-U12S",False),("Ram Server & Workstation Kingston DDR5",False)])
def test_only_real_parts_are_kept(name,excluded):
    assert excluded_product(name)==excluded
