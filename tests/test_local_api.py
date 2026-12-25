"""Kiểm tra tích hợp FastAPI trên MySQL local."""
import os
import uuid

import httpx
import pytest

from recommendation.performance import cpu_game, gpu_points
from recommendation.power import cpu_watts, gpu_watts

pytestmark=pytest.mark.integration


@pytest.fixture(scope="module")
def client():
    port=os.getenv("PC_INSIGHT_API","http://127.0.0.1:8000/api/v1")
    with httpx.Client(base_url=port,timeout=45) as api:
        try:
            r=api.get("/health")
        except httpx.TransportError:
            pytest.skip("Chạy start.bat để kiểm tra API và MySQL.")
        assert r.status_code==200 and r.json()["database"]=="mysql"
        yield api


def test_catalog_and_actual_compatibility_case(client):
    filters={"q":"GIGABYTE H610M-H V2","category":"mainboard"}
    board=client.get("/components",params=filters).json()["items"][0]
    cpu=client.get("/components",params={"q":"225 LGA1851","category":"cpu"}).json()["items"][0]
    assert board["specs"]["socket"]=="LGA1700" and cpu["specs"]["socket"]=="LGA1851"
    resp=client.post("/compatibility",json={"budget":16000000,"items":[{"component_id":cpu["id"]},{"component_id":board["id"]}]}).json()
    assert resp["status"]=="incompatible"
    assert any(r["key"]=="socket" and r["status"]=="incompatible" for r in resp["checks"])


def test_search_understands_category_words_and_typos(client):
    find=lambda q:client.get("/components",params={"q":q,"size":5}).json()["items"]
    for q,category,text in (("card đồ họa rtx 4060","gpu","4060"),("psu 650w","psu","650"),("gigabite b760","mainboard","b760")):
        items=find(q)
        assert items and all(p["category"]==category and text in p["name"].lower() for p in items)


def test_upgrades_are_faster_and_price_pages_have_data(client):
    find=lambda q,category: client.get("/components",params={"q":q,"category":category,"stock":"in"}).json()["items"][0]
    for q,category,score,budget in (("rtx 5070 12gb","gpu",gpu_points,30_000_000),("9800x3d","cpu",cpu_game,30_000_000)):
        old=find(q,category)
        found=client.post("/recommendations/upgrades",json={"items":[{"component_id":old["id"]}],"category":category,"upgrade_budget":budget}).json()["choices"]
        assert all(score(x["component"])>=score(old) and x["cost"]<=budget for x in found)
        assert category=="cpu" or found
    assert len(client.get("/analytics/trend").json()["points"])>=2
    moves=client.get("/analytics/movers").json()
    assert moves["rising"] and moves["falling"] and all(x["change_pct"]<0 for x in moves["falling"])


def test_prices_forecast_and_recommendation(client):
    summary=client.get("/analytics/summary").json()
    assert summary["components"]>=1_000 and summary["retailers"]>=3
    listings=client.get("/components",params={"category":"gpu","sort":"price_asc","size":8}).json()["items"]
    assert all(p["category"]=="gpu" for p in listings)
    if summary["mode"]=="demo":
        trend=client.get("/analytics/trend").json()
        assert trend["is_synthetic"] and len(trend["points"])>=7
        movements=client.get("/analytics/movers").json()
        choices=movements["falling"]+movements["rising"]
        predicted=next((p for item in choices if (p:=client.get(f"/forecasts/{item['id']}").json())["status"]=="available"),None)
        assert predicted is not None
        pid=predicted["component_id"]
        assert client.get(f"/prices/{pid}/history",params={"mode":"live"}).json()["is_synthetic"] is False
        assert predicted["status"]=="available" and predicted["is_synthetic"]
        assert all(predicted["predictions"][i-1]["horizon"]==i for i in (7,14,30))
    elif summary["has_forecasts"]:
        found=[client.get(f"/forecasts/{p['id']}").json() for p in listings]
        assert any(x["status"]=="available" and all(p["lower"]<=p["price"]<=p["upper"] for p in x["predictions"]) for x in found)
    suggestions=client.post("/recommendations",json={"budget":20_000_000,"use_case":"Gaming AAA"}).json()
    assert len(suggestions["builds"])==3
    assert all(len(x["items"])==8 and x["status"]!="incompatible" and x["total"]<=20_000_000 for x in suggestions["builds"])
    for build in suggestions["builds"]:
        parts={item["category"]:item for item in build["items"]}
        assert gpu_watts(parts["gpu"])+cpu_watts(parts["cpu"])+100<=parts["psu"]["specs"]["wattage"]
    retained=next(item for item in suggestions["builds"][0]["items"] if item["category"]=="cpu")
    reuse=client.post("/recommendations",json={"budget":20_000_000,"use_case":"Gaming AAA",
                      "owned_items":[{"component_id":retained["id"],"owned":True}]}).json()
    assert reuse["builds"] and all(any(item["id"]==retained["id"] and item["owned"] and item["price"]==0
        for item in build["items"]) for build in reuse["builds"])
    limited=client.post("/recommendations",json={"budget":20_000_000,"use_case":"Gaming AAA","max_shops":2}).json()["builds"]
    assert limited and all(len({item["offer"]["retailer"] for item in build["items"]})<=2 for build in limited)
    office=client.post("/recommendations",json={"budget":15_000_000,"use_case":"Văn phòng"}).json()["builds"]
    assert office and any(all(item["category"]!="gpu" for item in build["items"]) and build["missing"]==[] for build in office)


def test_sold_out_part_gets_a_replacement(client):
    wish={"budget":20_000_000,"use_case":"Gaming eSports","max_shops":3}
    build=client.post("/recommendations",json=wish).json()["builds"][0]
    items=[{"component_id":x["id"],"offer_id":x["offer"]["id"]} for x in build["items"]]
    old=next(x for x in build["items"] if x["category"]=="ram")
    body={"request":wish,"build":{"items":items},"category":"ram","skip":[]}
    choices=client.post("/recommendations/replacements",json=body).json()["choices"]
    assert choices
    for choice in choices:
        after=choice["after"]
        assert choice["id"]!=old["id"] and after["status"]!="incompatible" and after["remaining"]>=0
        assert len({x["offer"]["retailer"] for x in after["items"]})<=3
        assert {x["id"] for x in after["items"]}=={x["id"] for x in build["items"]}-{old["id"]}|{choice["id"]}
    assert client.post("/recommendations/replacements",json={**body,"category":"monitor"}).status_code==422


def test_auth_ownership_and_optional_ai(client):
    from sqlalchemy import delete
    from backend.app.database import SessionLocal
    from backend.app.models import User
    emails=[]
    def signup():
        email="test-"+uuid.uuid4().hex[:8]+"@pc-insight.test"
        emails.append(email)
        body={"email":email,"name":"Kiểm thử ứng dụng","password":uuid.uuid4().hex}
        r=client.post("/auth/register",json=body)
        assert r.status_code==201
        login=client.post("/auth/login",json=body)
        assert login.status_code==200
        return login.json()
    try:
        account=signup()
        outsider=signup()
        headers={"Authorization":"Bearer "+account["access_token"]}
        external={"Authorization":"Bearer "+outsider["access_token"]}
        assert client.get("/admin/overview",headers=headers).status_code==403
        one=client.get("/components",params={"category":"cpu","size":1}).json()["items"][0]
        owned={"component_id":one["id"],"owned":True}
        price=client.post("/compatibility",json={"items":[owned],"budget":5000000}).json()
        assert price["total"]==0 and price["items"][0]["owned"] and price["remaining"]==5000000
        build=client.post("/builds",headers=headers,json={"name":"Cấu hình thử","items":[owned]}).json()
        assert build["items"][0]["owned"] is True
        assert client.delete(f"/builds/{build['id']}",headers=external).status_code==404
        shared=client.post(f"/builds/{build['id']}/share",headers=headers).json()
        shared_build=client.get(f"/builds/shared/{shared['share_code']}")
        assert shared_build.status_code==200 and shared_build.json()["items"][0]["owned"]
        assert client.put(f"/watchlists/{one['id']}",headers=headers).status_code==204
        assert client.post("/alerts",headers=headers,json={"component_id":one["id"],"target":5000000}).status_code==201
        session=client.post("/chat/sessions",headers=headers,json={"title":"Hội thoại thử"}).json()
        assert client.get(f"/chat/sessions/{session['id']}",headers=external).status_code==404
        if not client.get("/chat/status").json()["configured"]:
            assert client.post(f"/chat/sessions/{session['id']}/messages",headers=headers,json={"message":"Xin chào"}).status_code==503
        token={"refresh_token":account["refresh_token"]}
        assert client.post("/auth/refresh",json=token).status_code==200
        assert client.post("/auth/refresh",json=token).status_code==401
    finally:
        with SessionLocal.begin() as db:
            db.execute(delete(User).where(User.email.in_(emails)))
