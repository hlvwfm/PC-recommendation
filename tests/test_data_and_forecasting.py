from datetime import date,timedelta
from pipeline.normalization import money, safe_url, spec_fields
from pipeline.extract import json_ld_product, microdata_offer, product_price, unpriced
from ml.forecast import forecast_points


def test_money_unknown_and_decimal_table():
    assert money("1.550.000 ₫")==1_550_000
    assert money("4990000.0")==4_990_000
    assert money("0") is None
    assert money("Liên hệ") is None
    assert safe_url("javascript:alert(1)")==""
    assert spec_fields("cpu","Xeon E5-2680 v4",{},"")["specs"].get("socket") is None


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


def test_forecast_walk_forward_and_gaps():
    start=date(2026,1,1)
    rows=[{"date":start+timedelta(days=i),"price":3_000_000+(i%7)*10_000} for i in range(120)]
    assert forecast_points(rows[:30]) is None
    assert forecast_points(rows[:30]+rows[31:]) is None
    data=forecast_points(rows)
    assert data["model"] in data["metrics"]
    for n in (7,14,30):
        p=data["predictions"][n-1]
        assert p["horizon"]==n and p["lower"]<=p["price"]<=p["upper"]


def test_microdata_price_and_zero_price():
    html='<h1>RAM 16GB</h1><meta itemprop="priceCurrency" content="VND"/><meta itemprop="price" content="1650000"/><link itemprop="availability" href="http://schema.org/InStock"/>'
    name,offer=microdata_offer(html)
    assert name=="RAM 16GB" and product_price({"offers":offer},"x")[1]==1_650_000
    assert microdata_offer("<h1>RAM</h1>") is None
    assert unpriced({"priceCurrency":"VND","price":"0"})
    assert not unpriced({"priceCurrency":"VND","price":"1650000"}) and not unpriced({"price":0})
