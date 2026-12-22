import re

from backend.app.search_query import pattern, read_query


def test_category_words_and_units_are_understood():
    assert read_query("card đồ họa rtx 4060")==(("gpu",),["rtx","4060"])
    assert read_query("VGA RTX 4070 Ti Super")==(("gpu",),["rtx","4070tisuper"])
    assert read_query("psu 650 w")==read_query("nguồn máy tính 650W")==(("psu",),["650w"])
    assert read_query("tản nhiệt CPU")==(("cooler",),[]) and read_query("tản nước 240mm")==(("cooler",),["nuoc","240mm"])
    assert read_query("nguồn cooler master")==(("psu",),["cooler","master"]) and read_query("cooler master")[0]==()
    assert read_query("ổ cứng 1 tb")==(("ssd","hdd"),["1tb"])
    assert read_query("ryzen 5 5600 x")==((),["ryzen","5","5600x"])
    assert read_query("cpu","cooler")==((),["cpu"])
    assert read_query("  ")==((),[])


def test_numbers_match_the_ways_shops_write_them():
    found=lambda word,name:bool(re.search(pattern(word),name,re.I))
    assert all(found("rtx4060",name) for name in ("RTX 4060","RTX4060","RTX-4060"))
    assert all(found("1tb",name) for name in ("SSD 1TB","SSD 1 TB","SSD 1000GB","SSD 1024GB")) and not found("1tb","SSD 11TB")
    assert found("1000gb","SSD 1TB") and found("360mm","AIO 360 RGB") and found("i5-12400f","Core i5 12400F")
    assert not found("4060","RTX 14060") and not found("500gb","SSD 2500GB")
