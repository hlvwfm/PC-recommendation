"""Kiểm tra trên SQLite trong bộ nhớ, không cần MySQL hay ứng dụng đang chạy."""
import json
import re
from collections import defaultdict, deque
from datetime import datetime
from itertools import product

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from backend.app import catalog, features, main
from backend.app.auth import get_user
from backend.app.database import Base, get_db
from backend.app.models import (Alert, Build, BuildItem, Component, ComponentSpec, MatchCandidate, ModelMetric, ModelVersion, Offer,
                                PipelineRun, PriceHistory, Retailer, TrainingRun, User, Watch)
from backend.app.market import UpgradeRequest, upgrades
from ml import train
from pipeline import run_batch
from pipeline.run_batch import link_products, store_rows
from recommendation import service
from recommendation.compatibility import REQUIRED, cooling_rule, evaluate, evidence
from recommendation.power import cpu_watts, gpu_watts
from scripts import bootstrap


@pytest.fixture
def sessions():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    @event.listens_for(engine,"before_cursor_execute",retval=True)
    def mysql_ignore(_conn,_cursor,sql,params,_context,_many):
        return sql.replace("UPDATE IGNORE","UPDATE OR IGNORE").replace("INSERT IGNORE","INSERT OR IGNORE"),params
    Base.metadata.create_all(engine)
    catalog.moves_cache.clear()
    return sessionmaker(engine,expire_on_commit=False)


@pytest.fixture
def api(sessions,monkeypatch):
    def db():
        with sessions() as session:
            yield session
    monkeypatch.setitem(main.app.dependency_overrides,get_db,db)
    monkeypatch.setattr(main,"buckets",defaultdict(deque))
    return TestClient(main.app,base_url="http://testserver/api/v1/")


@pytest.fixture
def sign_in(monkeypatch):
    return lambda role="user":monkeypatch.setitem(main.app.dependency_overrides,get_user,lambda:User(id=1,role=role))


def test_linking_joins_two_shops_and_moves_the_alert(sessions):
    with sessions.begin() as db:
        for id_,shop,name in ((1,"hacom","CPU Intel Core i5-12400F"),(2,"phongvu","CPU Intel Core i5-12400F"),(3,"memoryzone","CPU Intel Core i5-12400")):
            db.add_all([Component(id=id_,match_key=str(id_),category="cpu",name=name,active=True),
                        ComponentSpec(component_id=id_,values={"socket":"LGA1700"},provenance={}),
                        Offer(id=id_,component_id=id_,retailer=shop,url_key=str(id_),url=f"https://x/{id_}",price=3_000_000,stock="in")])
        db.add(Alert(user_id=1,component_id=2,target=1))
    with sessions.begin() as db:
        link_products(db)
    with sessions() as db:
        assert {x.id:x.component_id for x in db.query(Offer)}=={1:1,2:1,3:3}
        assert db.query(Alert).one().component_id==1


def test_linking_leaves_hidden_parts_alone(sessions):
    with sessions.begin() as db:
        for id_,shop,active in ((1,"nguyencongpc",False),(2,"hacom",True)):
            db.add_all([Component(id=id_,match_key=str(id_),category="cpu",name="CPU AMD Ryzen 7 9850X3D",active=active),
                        ComponentSpec(component_id=id_,values={},provenance={}),
                        Offer(id=id_,component_id=id_,retailer=shop,url_key=str(id_),url=f"https://x/{id_}",price=3_000_000,stock="in")])
    with sessions.begin() as db:
        link_products(db)
    with sessions() as db:
        assert {x.id:x.component_id for x in db.query(Offer)}=={1:1,2:2}


def add_parts(sessions,rows):
    """rows: (id, nhóm, tên, thông số, giá)"""
    with sessions.begin() as db:
        db.add(Retailer(code="hacom",label="HACOM",website=""))
        for id_,category,name,specs,price in rows:
            db.add_all([Component(id=id_,match_key=str(id_),category=category,name=name,active=True),
                        ComponentSpec(component_id=id_,values=specs,provenance={}),
                        Offer(id=id_,component_id=id_,retailer="hacom",url_key=str(id_),url=f"https://x/{id_}",price=price,stock="in")])


def upgrade_ids(sessions,build,category):
    with sessions() as db:
        found=upgrades(UpgradeRequest(items=[{"component_id":x} for x in build],category=category,upgrade_budget=9_000_000),db)
    return [x["component"]["id"] for x in found["choices"]]


S1200={"socket":"LGA1200"}
BOARD={**S1200,"ddr":"DDR4","chipset":"H510"}


def test_upgrades_need_a_known_socket_and_ram_type(sessions):
    add_parts(sessions,[
        (1,"cpu","CPU Intel Core i3-10105F",{**S1200,"cores":4},2_000_000),(2,"mainboard","Mainboard H510M",BOARD,1_500_000),
        (3,"ram","RAM 8GB DDR4",{"ddr":"DDR4","capacity_gb":8},500_000),(4,"cooler","Tản nhiệt khí A",{"sockets":["LGA1200"]},300_000),
        (10,"cpu","CPU AMD Ryzen 9 5950X",{"cores":16},8_000_000),(11,"cpu","CPU Intel Core i7-11700",{**S1200,"cores":8},6_000_000),
        (20,"mainboard","Mainboard B550M",{"ddr":"DDR4","chipset":"B550"},3_000_000),(21,"mainboard","Mainboard B560M",{**S1200,"chipset":"B560"},2_900_000),
        (22,"mainboard","Mainboard B560M DDR4",{**BOARD,"chipset":"B560"},2_000_000),
        (30,"ram","RAM 32GB",{"capacity_gb":32},900_000),(31,"ram","RAM 32GB DDR4",{"ddr":"DDR4","capacity_gb":32},1_500_000),
        (40,"cooler","Tản nhiệt khí B",{},900_000),(41,"cooler","Tản nhiệt khí C",{"sockets":["AM4"]},800_000),(42,"cooler","Tản nhiệt khí D",{"sockets":["LGA1200"]},700_000)])
    for category,good in (("cpu",11),("mainboard",22),("ram",31),("cooler",42)):
        assert upgrade_ids(sessions,(1,2,3,4),category)==[good],category


def test_gpu_upgrade_ignores_an_unknown_socket(sessions):
    add_parts(sessions,[(1,"cpu","CPU Intel Core i5-12400F",{"socket":"LGA1700","cores":6},3_000_000),(2,"mainboard","Mainboard B660M",{"ddr":"DDR4"},2_000_000),
                        (3,"gpu","VGA GTX 1650 4GB",{"vram_gb":4},3_000_000),(4,"gpu","VGA RTX 4060 8GB",{"vram_gb":8},8_000_000)])
    assert upgrade_ids(sessions,(1,2,3),"gpu")==[4]


def test_new_power_supply_reaches_the_recommended_level(sessions):
    add_parts(sessions,[(1,"cpu","CPU Intel Core i5-12400F",{"socket":"LGA1700","cores":6},3_000_000),(2,"gpu","VGA RTX 4070 12GB",{"vram_gb":12},14_000_000),
                        (3,"psu","Nguồn 450W",{"wattage":450},700_000),(4,"psu","Nguồn 550W",{"wattage":550},900_000),(5,"psu","Nguồn 650W",{"wattage":650},1_100_000)])
    assert upgrade_ids(sessions,(1,2,3),"psu")==[5]


def test_upgrades_skip_doubtful_cpu_and_board_pairs(sessions):
    add_parts(sessions,[(1,"cpu","CPU Intel Core i3-10105F",{**S1200,"cores":4},2_000_000),(2,"mainboard","Mainboard H410M",{**BOARD,"chipset":"H410"},1_000_000),
                        (3,"cpu","CPU Intel Core i5-11400F",{**S1200,"cores":6},3_000_000),(4,"cpu","CPU Intel Core i5-10400F",{**S1200,"cores":6},2_500_000),
                        (5,"mainboard","Mainboard H510M",BOARD,900_000)])
    assert upgrade_ids(sessions,(1,2),"cpu")==[4]
    assert upgrade_ids(sessions,(3,),"mainboard")==[5]


CARD={"power_connectors":"1x 8-pin","length_mm":240}
SUPPLY={"gpu_connectors":"2 x 8-pin","form_factor":"ATX"}
SHOP=[
    (1,"cpu","CPU Intel Core i5-12400F",{"socket":"LGA1700","cores":6},3_000_000),(2,"cpu","CPU Intel Core i5-13400F",{"socket":"LGA1700","cores":10},4_500_000),
    (3,"cpu","CPU Intel Core i5-11400F",{**S1200,"cores":6},2_000_000),(4,"cpu","CPU Intel Core i3-10105F",{**S1200,"cores":4},2_600_000),
    (5,"mainboard","Mainboard H610M",{"socket":"LGA1700","ddr":"DDR4","chipset":"H610","form_factor":"MATX","ram_slots":2,"m2_slots":1,"sata_ports":4},1_800_000),
    (6,"mainboard","Mainboard H410M",{**S1200,"ddr":"DDR4","chipset":"H410","form_factor":"MATX","ram_slots":2,"m2_slots":1,"sata_ports":4},1_000_000),
    (7,"ram","RAM 16GB (2x8GB) DDR4",{"ddr":"DDR4","capacity_gb":16,"modules":2},1_200_000),
    (8,"gpu","VGA GTX 1650 4GB",{**CARD,"vram_gb":4},3_000_000),(9,"gpu","VGA RTX 4060 8GB",{**CARD,"vram_gb":8},8_000_000),
    (10,"gpu","VGA RTX 4070 12GB",{**CARD,"vram_gb":12},14_000_000),(11,"ssd","SSD NVMe 500GB",{"capacity_gb":500,"interface":"nvme"},1_000_000),
    (12,"psu","Nguồn 350W",{**SUPPLY,"wattage":350},400_000),(13,"psu","Nguồn 450W",{**SUPPLY,"wattage":450},700_000),(14,"psu","Nguồn 550W",{**SUPPLY,"wattage":550},900_000),
    (18,"psu","Nguồn 650W",{**SUPPLY,"wattage":650},1_100_000),
    (15,"case","Vỏ case ATX",{"supported_form_factors":["ATX","MATX"],"gpu_max_mm":330,"cooler_max_mm":160},600_000),
    (16,"cooler","Tản nhiệt khí",{"sockets":["LGA1700","LGA1200"],"height_mm":155},400_000)]
GRAPHICS_CPU=(19,"cpu","CPU Intel Core i5-12400",{"socket":"LGA1700","cores":6},3_300_000)
WANTED_PSU={8:300,9:550,10:650,20:550}
HDD=(17,"hdd","HDD 1TB",{"capacity_gb":1000,"interface":"sata"},1_000_000)
DOUBTFUL_IDS={3,6}
TITLES={"Tối ưu chi phí":0.6,"Cân bằng":0.8,"Ưu tiên hiệu năng":1.0}
NORMAL={"Tối ưu chi phí":"Ưu tiên hiệu năng và linh kiện có thông số rõ ràng trong khoảng 60% ngân sách, phần còn lại để dành nâng cấp.",
        "Cân bằng":"Ưu tiên hiệu năng và linh kiện có thông số rõ ràng trong khoảng 80% ngân sách.","Ưu tiên hiệu năng":"Ưu tiên hiệu năng và linh kiện có thông số rõ ràng trong toàn bộ ngân sách."}
OTHER="Phương án linh kiện khác; điểm hiệu năng không cao hơn phương án trước."


def recommend(sessions,budget,use_case="Gaming eSports",owned=(),**request):
    with sessions() as db:
        return service.recommendations(db,service.RecommendRequest(budget=budget,use_case=use_case,owned_items=[{"component_id":x} for x in owned],**request))["builds"]


def ids(build):
    return {item["category"]:item["id"] for item in build["items"]}


def load(parts):
    return cpu_watts(parts["cpu"])+(gpu_watts(parts["gpu"]) or 0 if "gpu" in parts else 0)


def all_builds(sessions,budget,use_case,shop):
    """Thử mọi tổ hợp: [(giá trị mục tiêu, điểm, giá, tập mã)]. Luật được viết lại ở đây, trừ evaluate và cooling_rule."""
    with sessions() as db:
        pool=service.options(db,service.RecommendRequest(budget=budget,use_case=use_case))
    no_card=use_case=="Lập trình"
    assert sum(len(x) for x in pool.values())==sum(row[4]<=budget for row in shop)+no_card
    known=lambda x:len(x["specs"])*300+evidence(x)*service.EVIDENCE_W
    best_card=max((known(x) for x in pool["gpu"] if x["id"]),default=0)
    result=[]
    for combo in product(*(pool[key] for key in REQUIRED)):
        parts={x["category"]:x for x in combo}
        price=sum(x["min_price"] for x in combo)
        report=evaluate([{**x,"price":x["min_price"],"quantity":1} for x in combo if x["id"]],None)
        if not parts["gpu"]["id"] and parts["cpu"]["id"]!=GRAPHICS_CPU[0]:
            continue
        if (report["status"]=="incompatible" or price>budget or DOUBTFUL_IDS<={x["id"] for x in combo}
                or cooling_rule(parts["cpu"],parts["cooler"])["status"]!="compatible"
                or any(x["key"]=="cooler_socket" and x["status"]!="compatible" for x in report["checks"])
                or parts["psu"]["specs"]["wattage"]<max(1.2*load(parts)+100,WANTED_PSU.get(parts["gpu"]["id"],0))
                or use_case in service.GAMING and round(service.cpu_game(parts["cpu"]))<60+round(.4*service.gpu_points(parts["gpu"]))):
            continue
        score=sum(x["performance"] for x in combo)
        value=score*1000+sum((known(x) if x["id"] else best_card)-x["min_price"]//1000 for x in combo)
        result.append((value,score,price,{x["id"] for x in combo}))
    return result


@pytest.mark.parametrize("use_case",["Gaming eSports","Lập trình"])
def test_solver_and_sentences_equal_trying_every_build(sessions,use_case):
    shop=[*SHOP,GRAPHICS_CPU]
    add_parts(sessions,shop)
    seen,without_card=set(),0
    for budget in (10_500_000,13_000_000,16_000_000,20_000_000,25_000_000,40_000_000):
        left,best=all_builds(sessions,budget,use_case,shop),[]
        builds={x["title"]:x for x in recommend(sessions,budget,use_case)}
        for title,share in TITLES.items():
            inside=[x for x in left if x[2]<=int(share*budget)]
            if not left:
                assert title not in builds
                continue
            build=builds[title]
            chosen=set(ids(build).values())|({0} if "gpu" not in ids(build) else set())
            without_card+=0 in chosen
            mine=next((x for x in left if x[3]==chosen),None)
            assert mine,(budget,title,chosen)  # đúng luật, trong ngân sách và khác ít nhất hai món
            assert (build["score"],build["total"])==mine[1:3] and build["remaining"]==budget-mine[2]>=0
            if inside:
                assert mine[0]==max(x[0] for x in inside),(budget,title)
                text=OTHER if best and mine[1]<=max(best) else NORMAL[title]
            else:
                assert mine[2]==min(x[2] for x in left),(budget,title)
                text="Cấu hình rẻ nhất trong các phương án còn lại" if best else "Cấu hình rẻ nhất đáp ứng yêu cầu"
                text+="." if share==1 else f"; ngân sách chưa đủ để giữ ở mức {share:.0%}."
            assert build["explanation"]==text,(budget,title)
            seen.add(text.split(";")[0])
            best.append(mine[1])
            left=[x for x in left if len(x[3]&chosen)<=len(REQUIRED)-2]
    assert OTHER.split(";")[0] in seen and "Cấu hình rẻ nhất đáp ứng yêu cầu" in seen and NORMAL["Tối ưu chi phí"] in seen
    assert bool(without_card)==(use_case=="Lập trình")


def test_office_pc_needs_no_card_unless_the_buyer_wants_one(sessions):
    add_parts(sessions,[*SHOP,GRAPHICS_CPU])
    first=recommend(sessions,20_000_000,"Văn phòng")[0]
    assert "gpu" not in ids(first) and ids(first)["cpu"]==19 and first["missing"]==[] and first["estimated_psu_w"]==225
    assert next(x for x in first["checks"] if x["key"]=="display")["status"]=="warning"
    for build in recommend(sessions,30_000_000,"Văn phòng",minimum_vram_gb=4)+recommend(sessions,30_000_000)+recommend(sessions,30_000_000,"Văn phòng",(8,)):
        assert "gpu" in ids(build)
    # CPU đuôi F không xuất hình được, nên không phải là bản nâng cấp cho máy không có card.
    assert upgrade_ids(sessions,(16,7,5,19),"cpu")==[]


def sell(db,id_,component,shop,price):
    db.add(Offer(id=id_,component_id=component,retailer=shop,url_key=str(id_),url="x",price=price,stock="in"))


def test_whole_pc_prices_are_not_recommended(sessions):
    add_parts(sessions,SHOP)
    with sessions.begin() as db:
        db.add_all([Retailer(code="nguyencongpc",label="NC",website=""),Retailer(code="phongvu",label="PV",website="")])
        for id_,part,shop in ((101,1,"nguyencongpc"),(102,7,"phongvu"),(104,5,"nguyencongpc")):
            sell(db,id_,part,shop,500_000)
    for build in recommend(sessions,20_000_000):
        # Chỉ giá CPU của Nguyễn Công PC bị loại, RAM và bo mạch vẫn lấy giá thấp nhất.
        assert 101 not in {x["offer"]["id"] for x in build["items"]}
        assert ids(build)["ram"]==7 and all(x["price"]==500_000 for x in build["items"] if x["id"] in {5,7})
    with sessions() as db:
        prices=lambda *chosen:[x["price"] for x in service.pricing(db,service.BuildRequest(items=[{"component_id":a,"offer_id":b} for a,b in chosen]))["items"]]
        assert prices((1,None),(7,None),(5,None))==[3_000_000,500_000,500_000] and prices((1,101))==[500_000]
        # CPU 2 giá lẻ 4,5 triệu, giá kèm bộ PC 500 nghìn không được dùng để nâng cấp.
        sell(db,105,2,"nguyencongpc",500_000)
        db.flush()
        found=lambda money:[x["component"]["id"] for x in upgrades(UpgradeRequest(items=[{"component_id":1}],category="cpu",upgrade_budget=money),db)["choices"]]
        assert found(1_000_000)==[] and found(5_000_000)==[2]


def test_shop_limit_equals_trying_every_pair_of_shops(sessions):
    """Giới hạn 2 cửa hàng phải cho kết quả bằng cách giải riêng từng cặp cửa hàng rồi lấy bản tốt nhất."""
    add_parts(sessions,SHOP)
    shops=("gearvn","memoryzone","nguyencongpc")
    with sessions.begin() as db:
        db.add_all([Retailer(code=x,label=x,website="") for x in shops])
        for id_,*_,price in SHOP:
            db.get(Offer,id_).retailer=shops[id_%3]
            if id_%2:
                sell(db,200+id_,id_,shops[(id_+1)%3],price+150_000)
    value=lambda build:(build["score"]*1000+sum(len(x["specs"])*300+evidence(x)*service.EVIDENCE_W-x["price"]//1000 for x in build["items"]))
    shops_of=lambda build:{x["offer"]["retailer"] for x in build["items"]}
    budget=40_000_000
    limited=recommend(sessions,budget,max_shops=2)
    assert limited and all(len(shops_of(x))<=2 for x in limited) and len(shops_of(recommend(sessions,budget)[0]))==3
    found=[]
    for closed in shops:
        with sessions.begin() as db:
            for offer in db.query(Offer):
                offer.stock="out" if offer.retailer==closed else "in"
        found+=[value(x) for x in recommend(sessions,budget)[:1]]
    assert value(limited[0])==max(found)


def test_builds_differ_by_product_not_by_shop(sessions):
    """Cùng một linh kiện ở hai cửa hàng vẫn là một linh kiện."""
    add_parts(sessions,SHOP)
    with sessions.begin() as db:
        db.add(Retailer(code="gearvn",label="G",website=""))
        for id_,*_,price in SHOP:
            sell(db,200+id_,id_,"gearvn",price)
    for shops in (None,2):
        parts=[set(ids(x).values()) for x in recommend(sessions,40_000_000,max_shops=shops)]
        assert len(parts)>1 and all(len(a-b)>=2 for i,a in enumerate(parts) for b in parts[:i])


def test_build_sentences(sessions):
    add_parts(sessions,SHOP)
    texts=lambda budget:[x["explanation"] for x in recommend(sessions,budget)]
    assert texts(25_000_000)==list(NORMAL.values())
    assert texts(60_000_000)==[NORMAL["Tối ưu chi phí"],OTHER,OTHER]
    first,*rest=recommend(sessions,11_500_000)
    assert first["total"]>0.6*11_500_000 and first["explanation"]=="Cấu hình rẻ nhất đáp ứng yêu cầu; ngân sách chưa đủ để giữ ở mức 60%."
    assert rest and not any("đáp ứng yêu cầu" in x["explanation"] or x["explanation"] in NORMAL.values() and x["score"]<=first["score"] for x in rest)


def test_equal_score_is_not_called_the_best(sessions):
    """Bản thứ hai chỉ khác hãng RAM và SSD, nên điểm bằng bản đầu."""
    add_parts(sessions,[x for x in SHOP if x[0] in {1,5,7,8,11,13,15,16}]+[(20,"ram","RAM 16GB (2x8GB) DDR4 B",SHOP[6][3],1_250_000),(21,"ssd","SSD NVMe 500GB B",SHOP[10][3],1_050_000)])
    first,second=recommend(sessions,40_000_000)[:2]
    assert first["score"]==second["score"] and [x["explanation"] for x in (first,second)]==[NORMAL["Tối ưu chi phí"],OTHER]


def test_cheapest_sentence_is_true_with_low_power(sessions):
    """Hai card dùng chung bộ nguồn 450 W: bản tốn thêm 60 W rẻ hơn 20 nghìn đồng, nên nó mới là cấu hình rẻ nhất."""
    add_parts(sessions,[x for x in SHOP if x[1]!="gpu"]+[(20,"gpu","VGA GTX 1650 4GB A",{**CARD,"vram_gb":4,"tdp_w":160},3_000_000),
                                                       (21,"gpu","VGA GTX 1650 4GB B",{**CARD,"vram_gb":4,"tdp_w":100},3_020_000)])
    first=recommend(sessions,12_000_000,prefer_low_power=True)[0]
    assert "rẻ nhất đáp ứng" in first["explanation"] and (ids(first)["gpu"],ids(first)["psu"])==(20,13)


def test_new_power_supply_has_a_margin_and_an_owned_one_only_has_to_fit(sessions):
    add_parts(sessions,SHOP)
    for use_case in ("Gaming eSports","Lập trình"):
        for budget in (12_000_000,20_000_000,30_000_000):
            for build in recommend(sessions,budget,use_case):
                parts={x["category"]:x for x in build["items"]}
                assert parts["psu"]["specs"]["wattage"]>=1.2*load(parts)+100
    builds=recommend(sessions,30_000_000,owned=[12])
    assert builds and all(ids(x)["psu"]==12 and x["estimated_psu_w"]<=350 for x in builds)
    assert any(ids(x)["gpu"]==9 for x in builds)  # 125+115+100 W vừa đủ, dù dưới mức dư 1,2


def test_owned_hdd_does_not_replace_the_ssd(sessions):
    add_parts(sessions,[*SHOP,HDD])
    builds=recommend(sessions,20_000_000,owned=[17])
    assert builds
    for build in builds:
        assert ids(build)["ssd"]==11 and ids(build)["hdd"]==17 and len(build["items"])==9
        assert next(x for x in build["items"] if x["category"]=="hdd")["price"]==0


def replace(sessions,build,category,skip=(),budget=30_000_000,use_case="Gaming eSports",**request):
    items=[{"component_id":x["id"],"offer_id":x["offer"] and x["offer"]["id"],"owned":x["owned"]} for x in build["items"]]
    with sessions() as db:
        return service.replacements(db,service.ReplaceRequest(request={"budget":budget,"use_case":use_case,**request},build={"items":items},category=category,skip=skip))


def test_replacements_equal_trying_every_part(sessions):
    shop=[*SHOP,(20,"gpu","VGA RTX 4060 8GB OC",{**CARD,"vram_gb":8},8_300_000),(21,"cooler","Tản nhiệt khí AMD",{"sockets":["AM4","AM5"],"height_mm":150},100_000)]
    add_parts(sessions,shop)
    for budget in (17_000_000,20_000_000,30_000_000):
        valid=[frozenset(row[3]) for row in all_builds(sessions,budget,"Gaming eSports",shop)]
        for build in recommend(sessions,budget):
            for category,old in ids(build).items():
                kept=set(ids(build).values())-{old}
                expected={next(iter(x-kept)) for x in valid if kept<x and old not in x}
                found=replace(sessions,build,category,budget=budget)["choices"]
                assert len(found)==min(3,len(expected)) and {x["id"] for x in found}<=expected,(budget,category)
                for choice in found:
                    after=choice["after"]
                    assert set(ids(after).values())==kept|{choice["id"]} and after["remaining"]>=0
                    assert after["total"]==sum(x["price"] for x in after["items"])


def test_replacement_is_the_closest_part_and_never_a_skipped_one(sessions):
    add_parts(sessions,[*SHOP,(20,"gpu","VGA RTX 4060 8GB OC",{**CARD,"vram_gb":8},8_300_000)])
    build=next(x for x in recommend(sessions,30_000_000,owned=(16,)) if ids(x)["gpu"]==9)
    first=replace(sessions,build,"gpu")["choices"]
    assert first[0]["id"]==20 and first[0]["score_change"]==0
    assert all(x["id"] not in {9,20} for x in replace(sessions,first[0]["after"],"gpu",skip=[9])["choices"])
    for category in ("cooler","monitor"):  # đã sở hữu, không có trong cấu hình
        with pytest.raises(HTTPException):
            replace(sessions,build,category)
    nothing=replace(sessions,build,"case")
    assert nothing["choices"]==[] and nothing["message"]


def test_only_parts_in_stock_when_the_buyer_asks(sessions):
    add_parts(sessions,[*SHOP,(20,"case","Vỏ case ATX B",SHOP[15][3],700_000),(21,"case","Vỏ case ATX C",SHOP[15][3],800_000)])
    with sessions.begin() as db:
        db.add(Retailer(code="b",label="B",website=""))
        for id_ in (15,20,7):
            db.get(Offer,id_).stock="unknown"
        sell(db,107,7,"b",1_500_000)  # RAM rẻ nhất chưa rõ tồn kho, cửa hàng B đắt hơn nhưng còn hàng
    build=recommend(sessions,30_000_000)[0]
    assert ids(build)["case"]==15 and next(x for x in build["items"] if x["id"]==7)["offer"]["id"]==7
    build=recommend(sessions,30_000_000,in_stock_only=True)[0]
    assert ids(build)["case"]==21 and {x["offer"]["stock"] for x in build["items"]}=={"in"}
    assert next(x for x in build["items"] if x["id"]==7)["price"]==1_500_000
    assert [x["id"] for x in replace(sessions,build,"case")["choices"]]==[20,15]
    assert replace(sessions,build,"case",in_stock_only=True)["choices"]==[]


def test_replacement_keeps_the_shop_limit(sessions):
    add_parts(sessions,[*SHOP,(20,"case","Vỏ case ATX B",SHOP[15][3],700_000),(21,"case","Vỏ case ATX C",SHOP[15][3],800_000)])
    with sessions.begin() as db:
        db.add_all([Retailer(code="b",label="B",website=""),Retailer(code="c",label="C",website="")])
        db.get(Offer,11).retailer="b"; db.get(Offer,20).retailer="c"; db.get(Offer,21).retailer="b"
    build=recommend(sessions,30_000_000,max_shops=2)[0]
    assert ids(build)["case"]==15 and len({x["offer"]["retailer"] for x in build["items"]})==2
    assert [x["id"] for x in replace(sessions,build,"case",max_shops=2)["choices"]]==[21]
    assert [x["id"] for x in replace(sessions,build,"case")["choices"]]==[20,21]


def test_cooler_with_an_unclear_socket_is_used_only_when_owned(sessions):
    unclear=(20,"cooler","Tản nhiệt khí AMD",{"sockets":["AM4","AM5"],"height_mm":150},100_000)
    add_parts(sessions,[*SHOP,unclear])
    builds=recommend(sessions,30_000_000)
    assert builds and all(ids(build)["cooler"]==16 for build in builds)
    owned=recommend(sessions,30_000_000,owned=(20,))
    assert owned and all(ids(build)["cooler"]==20 and build["status"]=="unknown" for build in owned)


def test_doubtful_pair_is_used_only_when_both_parts_are_owned(sessions):
    add_parts(sessions,SHOP)
    pair=lambda build:{ids(build)["cpu"],ids(build)["mainboard"]}
    # Cặp 3+6 rẻ nhất trong cửa hàng, và CPU 3 mạnh nhất cho bo mạch 6.
    for owned in ((),(6,),(3,)):
        for budget in (10_500_000,13_000_000,30_000_000):
            assert all(pair(x)!=DOUBTFUL_IDS for x in recommend(sessions,budget,"Lập trình",owned)),(owned,budget)
    assert ids(recommend(sessions,30_000_000,"Lập trình",(6,))[0])["cpu"]==4
    builds=recommend(sessions,30_000_000,"Lập trình",(3,6))
    assert builds and all(pair(x)==DOUBTFUL_IDS and x["status"]!="incompatible" for x in builds)


def test_big_power_supply_is_reachable_behind_many_cheap_ones(sessions):
    add_parts(sessions,[x for x in SHOP if x[1] not in {"gpu","psu"}]+[(20,"gpu","VGA RTX 4090 24GB",{**CARD,"vram_gb":24},45_000_000)]
              +[(30+n,"psu",f"Nguồn 450W mẫu {n}",{**SUPPLY,"wattage":450},400_000+n) for n in range(13)]
              +[(50,"psu","Nguồn 1000W",{**SUPPLY,"wattage":1000},2_000_000)])
    builds=recommend(sessions,100_000_000,"AI và Machine Learning")
    assert builds and all(ids(x)["psu"]==50 for x in builds)


def test_saved_build_opens_when_shops_or_parts_are_gone(sessions,api,sign_in):
    sign_in()
    add_parts(sessions,[(1,"cpu","CPU Intel Core i5-12400F",{"socket":"LGA1700"},3_000_000),(2,"ram","RAM 16GB DDR4",{"ddr":"DDR4"},1_000_000),
                        (3,"ssd","SSD A",{},1_500_000),(4,"ssd","SSD B",{},900_000),(5,"case","Vỏ case",{},600_000),(6,"gpu","VGA RTX 4060",{},8_000_000)])
    with sessions.begin() as db:
        db.add_all([Offer(id=n,component_id=1,retailer="hacom",url_key=str(n),url="x",price=price,stock=stock)
                    for n,price,stock in ((11,3_300_000,"in"),(12,3_200_000,"in"),(13,2_000_000,"out"),(14,None,"in"))])
        db.add(Offer(id=15,component_id=6,retailer="hacom",url_key="15",url="x",price=None,stock="in"))
        db.get(Offer,1).stock=db.get(Offer,6).stock="out"
        db.get(Component,2).active=db.get(Component,5).active=False
    # (mục đã lưu, nơi bán dùng để tính giá, giá, còn trong danh mục, mã lỗi khi lưu lại nguyên trạng)
    cases=(({"component_id":1,"offer_id":1},12,3_200_000,True,422),({"component_id":2,"offer_id":2},None,None,False,404),
           ({"component_id":3,"offer_id":4},3,1_500_000,True,422),({"component_id":5,"owned":True},None,0,False,404),
           ({"component_id":6,"offer_id":6},None,None,True,422))
    opened=api.post("compatibility",json={"items":[x[0] for x in cases],"budget":20_000_000})
    assert opened.status_code==200
    report=opened.json()
    assert [(x["offer"] and x["offer"]["id"],x["price"],x["active"]) for x in report["items"]]==[x[1:4] for x in cases]
    assert all(x["name"] for x in report["items"]) and (report["total"],report["known_total"])==(4_700_000,False)
    for item,*_,code in cases:
        assert api.post("builds",json={"name":"Bản cũ","items":[item]}).status_code==code
        assert api.post("recommendations/upgrades",json={"items":[item],"category":"psu","upgrade_budget":5_000_000}).status_code==code
    refreshed=[{**x,"offer_id":x.get("offer_id") and (y["offer"] and y["offer"]["id"])} for (x,*_),y in zip(cases,report["items"])]
    assert api.post("builds",json={"name":"Còn linh kiện đã ẩn","items":refreshed}).status_code==404
    replaced=[x for x in refreshed if x["component_id"] not in {2,5}]
    saved=api.post("builds",json={"name":"Bản mới","items":replaced})
    assert saved.status_code==201 and [x["offer_id"] for x in saved.json()["items"]]==[12,3,None]
    assert len(api.get("builds").json())==1
    assert api.get("components/2").status_code==404


def test_approved_match_moves_user_data(sessions,api,sign_in,monkeypatch):
    sign_in("admin")
    monkeypatch.setattr(run_batch,"aggregate",lambda *_:None)
    add_parts(sessions,[(1,"cpu","CPU i5-12400F",{"socket":"LGA1700"},3_000_000),(2,"cpu","CPU Intel Core i5-12400F",{"socket":"LGA1700"},3_100_000)])
    with sessions.begin() as db:
        db.add_all([Offer(id=3,component_id=1,retailer="hacom",url_key="3",url="x",price=3_200_000,stock="in"),
                    Build(id=1,user_id=1,name="Một CPU"),Build(id=2,user_id=1,name="Cả hai CPU"),Alert(user_id=1,component_id=1,target=1),
                    BuildItem(build_id=1,component_id=1,offer_id=1,quantity=1),BuildItem(build_id=2,component_id=1,quantity=1),
                    BuildItem(build_id=2,component_id=2,quantity=1),
                    Watch(user_id=1,component_id=1),Watch(user_id=1,component_id=2),Watch(user_id=2,component_id=1),
                    *(MatchCandidate(id=n,offer_id=n,candidate_id=2,score=90,status="pending") for n in (1,3))])
    def state():
        with sessions() as db:
            return ({(x.build_id,x.component_id) for x in db.query(BuildItem)},{x.component_id for x in db.query(Alert)},
                    {(x.user_id,x.component_id) for x in db.query(Watch)},db.get(Component,1).active)
    before=state()
    assert api.patch("admin/matching/1",json={"approved":True}).status_code==200
    assert state()==before and before[3]  # sản phẩm cũ còn tin bán 3
    assert api.patch("admin/matching/3",json={"approved":True}).status_code==200
    # Người đã theo dõi hoặc đã lưu cả hai giữ nguyên hai dòng.
    assert state()==({(1,2),(2,1),(2,2)},{2},{(1,1),(1,2),(2,2)},False)
    assert api.post("compatibility",json={"items":api.get("builds").json()[1]["items"]}).json()["items"][0]["offer"]["id"]==1


def test_only_shops_that_sell_are_counted(sessions,api):
    add_parts(sessions,[(1,"ssd","SSD A",{},1_000_000)])
    with sessions.begin() as db:
        db.add_all([Retailer(code=x,label=x,website="") for x in ("phongvu","memoryzone")])
        db.add_all([Offer(id=2,component_id=1,retailer="phongvu",url_key="2",url="x",price=900_000,stock="out"),
                    Offer(id=3,component_id=1,retailer="memoryzone",url_key="3",url="x",price=None,stock="in")])
    found=api.get("components/1").json()
    assert (found["retailer_count"],found["min_price"],len(found["offers"]))==(1,1_000_000,3)


def test_newest_prices_come_from_finished_live_runs(sessions,api):
    add_parts(sessions,[(1,"ssd","SSD A",{},1),(2,"ssd","SSD B",{},1)])
    runs=[("live","success"),("live","partial"),("live","failed"),("live","running"),("archive","success"),("demo","success")]
    with sessions.begin() as db:
        db.get(Component,2).active=False
        db.add_all([PipelineRun(id=mode+status,source="hacom",mode=mode,status=status,snapshots=1,ended_at=datetime(2026,12,30-n)) for n,(mode,status) in enumerate(runs)])
        row=lambda day,run,price,offer=1,synthetic=False:PriceHistory(component_id=offer,offer_id=offer,batch_id=run,observed_at=datetime(2026,12,day),price=price,is_synthetic=synthetic)
        db.add_all([row(3,"livesuccess",3),row(5,"livepartial",5),row(4,"livesuccess",4),row(6,"livefailed",6),row(7,"liverunning",7),
                    row(8,"archivesuccess",8),row(9,"livesuccess",9,synthetic=True),row(10,"livesuccess",10,offer=2),row(11,"demosuccess",11)])
    assert [x["price"] for x in api.get("analytics/live-batch").json()["items"]]==[5,4,3]


def test_trend_is_empty_without_history(api):
    response=api.get("analytics/trend")
    assert response.status_code==200 and response.json()["points"]==[]


def test_price_moves_are_reused_until_data_changes(sessions,api):
    add_parts(sessions,[(1,"ssd","SSD A",{},1),(2,"ssd","SSD B",{},1)])
    row=lambda offer,day,price:PriceHistory(component_id=offer,offer_id=offer,batch_id="r",observed_at=datetime(2026,12,day),price=price,is_synthetic=catalog.MODE=="demo")
    with sessions.begin() as db:
        db.add_all([row(offer,day,price) for offer in (1,2) for day,price in ((1,1_000_000),(3,1_200_000))])
    reads=[]
    event.listen(sessions.kw["bind"],"before_cursor_execute",lambda _conn,_cursor,sql,*_:reads.append(sql) if "lag(" in sql else None)
    rising=lambda:{x["id"]:x["price"] for x in api.get("analytics/movers").json()["rising"]}
    assert rising()==rising()=={1:1_200_000,2:1_200_000} and len(reads)==1
    with sessions.begin() as db:
        db.add(row(1,4,1_500_000))
    assert rising()=={1:1_500_000,2:1_200_000} and len(reads)==2
    with sessions.begin() as db:
        part=db.get(Component,1)
        part.active,part.updated_at=False,datetime(2100,1,1)
    assert rising()=={2:1_200_000} and len(reads)==3
    # Quản trị viên duyệt ghép tin bán: chỉ tin bán và lịch sử giá đổi linh kiện.
    with sessions.begin() as db:
        db.add(Component(id=3,match_key="3",category="ssd",name="SSD C",active=True))
    rising()
    with sessions.begin() as db:
        offer=db.get(Offer,2)
        offer.component_id,offer.updated_at=3,datetime(2100,1,2)
        db.query(PriceHistory).filter_by(offer_id=2).update({"component_id":3})
    assert rising()=={3:1_200_000}


def test_admin_page_follows_the_assistant_switch(api,sign_in,monkeypatch):
    sign_in("admin")
    monkeypatch.setenv("OPENAI_API_KEY","x")
    monkeypatch.setenv("OPENAI_MODEL","x")
    for value in ("true","false"):
        monkeypatch.setenv("OPENAI_ENABLED",value)
        assert api.get("admin/settings").json()["ai_configured"] is api.get("chat/status").json()["configured"] is (value=="true")


def test_short_admin_password_stops_setup(sessions,monkeypatch):
    monkeypatch.setattr(bootstrap,"SessionLocal",sessions)
    def seed(email,password):
        monkeypatch.setenv("ADMIN_EMAIL",email)
        monkeypatch.setenv("ADMIN_PASSWORD",password)
        bootstrap.seed_admin()
        with sessions() as db:
            return [user.email for user in db.query(User)]
    assert seed("","")==[]
    with pytest.raises(RuntimeError,match="ADMIN_PASSWORD.*12"):
        seed("admin@x.vn","a"*11)
    assert seed("admin@x.vn","a"*12)==seed("admin@x.vn","ngắn")==["admin@x.vn"]


def test_every_admin_route_needs_an_admin(api,sign_in):
    routes=[(method,re.sub(r"\{\w+\}","1",x.path.removeprefix("/api/v1/"))) for x in main.app.routes if x.path.startswith("/api/v1/admin") for method in x.methods]
    assert len(routes)>=20
    codes=lambda:{(x,api.request(*x).status_code) for x in routes}
    assert codes()=={(x,401) for x in routes}
    sign_in()
    assert codes()=={(x,403) for x in routes}


def learned(sessions):
    with sessions() as db:
        return train.dataset(db)


def test_training_learns_the_price_on_sale(sessions,monkeypatch):
    M=1_000_000
    # Mỗi sản phẩm: các tin (giá, tình trạng) và giá phải học. None: không được học.
    cases=[([(5*M,"in"),(M,"out")],5*M),([(M,"out")],M),([(4*M,"unknown"),(M,"out")],4*M),([(None,"in"),(2*M,"out")],2*M),
           ([(6*M,"in"),(5*M,"in"),(3*M,"out")],5*M),([(None,"in")],None),([(3*M,"out"),(2*M,"out")],2*M)]
    names={8:"Máy bộ Dell 16GB",9:"RAM GearVN",10:"RAM GearVN và HACOM",11:"RAM thông số GearVN"}
    add_parts(sessions,[(n,"ram",names.get(n,f"RAM {n}"),{"capacity_gb":16},None) for n in range(1,12)])
    with sessions.begin() as db:
        shops=[(n,"hacom",price,stock) for n,(offers,_) in enumerate(cases,1) for price,stock in offers]
        shops+=[(8,"hacom",M,"in"),(9,"gearvn",M,"in"),(10,"gearvn",M,"in"),(10,"hacom",M,"in"),(11,"hacom",M,"in")]
        db.add_all([Offer(component_id=n,retailer=shop,url_key=f"o{i}",url="x",price=price,stock=stock) for i,(n,shop,price,stock) in enumerate(shops)])
        db.get(ComponentSpec,11).provenance={"capacity_gb":"https://gearvn.com/products/x"}
    monkeypatch.setattr(run_batch,"aggregate",lambda *_:None)
    with sessions.begin() as db:
        run=PipelineRun(id="r",source="all",mode="live",status="running",records=0)
        db.add(run)
        store_rows(db,run,{})  # lần nhập dữ liệu ẩn máy bộ
    table=learned(sessions)
    assert dict(zip(table["id"],table["price"]))=={n:price for n,(_,price) in enumerate(cases,1) if price}
    assert set(table.loc[~table["on_sale"],"id"])=={2,4,7}


DDR4={"capacity_gb":16,"modules":2,"ddr":"DDR4"}


@pytest.mark.parametrize("category,same,other",[
    ("cpu",["CPU Core i5 10400F","CPU Intel Core i5-10400","CPU Intel® Core™ i5-10400F"],
           ["CPU Intel Core i5-10400K","CPU Intel Core i5-10500","CPU Intel Core i5-11400F","CPU Intel Core i7-10400"]),
    ("cpu",["CPU Intel Xeon E5-2686 v4","Intel Xeon E5 2686 V4","CPU Xeon® E5-2686V4"],["CPU Intel Xeon E5-2686 v3","CPU Intel Xeon E5-2680 v4","CPU Intel Xeon Gold 6230"]),
    ("cpu",["CPU AMD Ryzen 5 7600","AMD Ryzen™ 5 7600"],["CPU AMD Ryzen 5 7600X","CPU Intel Core i5-7600"]),
    ("gpu",["NVIDIA RTX PRO 6000 Blackwell 96GB","Leadtek RTX PRO™ 6000 Max-Q","VGA RTX PRO 6000 Server Edition"],["NVIDIA RTX 6000 Ada 48GB","NVIDIA RTX A6000","NVIDIA RTX PRO 5000"]),
    ("gpu",["VGA ASUS Dual RTX 4060 8GB","VGA MSI GeForce RTX™ 4060 Ventus"],["VGA ASUS RTX 4060 Ti 8GB","VGA RTX 5060 8GB","VGA RX 7600"]),
    ("ram",[("RAM Kingston Fury 3200MHz","Kingston"),("RAM Kingston Beast 3200","Kingston (USA)"),("Ram 3200MT/s","KINGSTON")],
           [("RAM Kingston 3600MHz","Kingston"),("RAM 3200MHz","G.Skill"),("RAM Kingston 3200MHz","Kingston",{"ddr":"DDR5"}),
            ("RAM Kingston 3200MHz","Kingston",{"modules":1}),("RAM Kingston 3200MHz","Kingston",{"capacity_gb":32})]),
])
def test_same_product_has_one_model_group(category,same,other):
    def group(item):
        name,brand,*change=item if isinstance(item,tuple) else (item,None)
        return train.model_group(category,name,None,brand,{**DDR4,**(change[0] if change else {})})
    assert len({group(x) for x in same})==1
    assert len({group(x) for x in [same[0],*other]})==1+len(other)


def test_mdape_and_lookup_median():
    # Lệch 50%, 10%, 25%, 0% nên trung vị là 17,5%.
    assert train.evaluate(np.array([100,200,400,100]),np.array([150,180,300,100]))["mdape"]==17.5
    old=pd.DataFrame([(16,"DDR4",10),(16,"DDR4",20),(16,"DDR5",50),(32,"DDR4",90)],columns=["capacity_gb","ddr","price"])
    new=pd.DataFrame([(16,"DDR4"),(16,"DDR5"),(32,"DDR5"),(64,"DDR4"),(np.nan,"DDR4")],columns=old.columns[:2],index=[9,4,7,1,3])
    # Đúng cả hai; chỉ có dung lượng; dung lượng lạ và thiếu dung lượng dùng trung vị chung.
    assert train.lookup_median(old,new,"ram").tolist()==[15,50,90,35,35]


def test_estimate_and_training_use_the_same_inputs(sessions,api,monkeypatch,tmp_path):
    add_parts(sessions,[(1,"cpu","CPU Intel Core i5-12400F",{"cores":6},3_000_000),(2,"gpu","VGA RTX 4060 8GB",{"vram_gb":8,"length_mm":240},8_000_000),
                        (3,"ram","RAM 16GB",DDR4,1_000_000),(4,"ram","RAM 8GB",{"capacity_gb":8},500_000)])
    monkeypatch.setattr(features,"ROOT",tmp_path)
    file=tmp_path/"ml"/"artifacts"/"x.joblib"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"x")
    seen=[]
    class Spy:
        def predict(self,frame):
            seen.append(frame)
            return [1234.4]
    monkeypatch.setattr(features,"load_artifact",lambda *_:Spy())
    with sessions.begin() as db:
        db.get(Component,3).brand="Kingston"
        for category in ("cpu","gpu","ram"):
            schema=[*train.FEATURES[category],*(["score"] if category in train.SCORE else []),*train.TEXTS.get(category,["brand"])]
            db.add(ModelVersion(task="price_estimation:"+category,version="1",data_mode="live",active=True,metadata_json={
                "source_exclusions":["gearvn"],"artifact":"ml/artifacts/x.joblib","checksum":"0"*64,"feature_schema":schema,"name":"A","metrics":{"A":{"test":{"mdape":12.5}}}}))
    table=learned(sessions).set_index("id")
    for id_ in table.index:
        found=api.get(f"components/{id_}/estimate").json()
        assert (found["status"],found["estimated_price"],found["test_mdape"])==("available",1234,12.5)
        frame=seen.pop()
        pd.testing.assert_series_equal(frame.iloc[0],table.loc[id_,list(frame)],check_names=False,check_dtype=False)
    assert table.loc[1,"score"]>0 and table.loc[2,"score"]>0 and list(table.loc[[3,4],"ddr"])==["DDR4","unknown"]


def test_retraining_keeps_the_active_model_and_can_be_repeated(sessions,api,monkeypatch,tmp_path):
    add_parts(sessions,[(n,"ram",f"RAM {2133+n//12}MHz",{"capacity_gb":(8,16,32)[n%3],"modules":1+n%2,"ddr":("DDR4","DDR5")[n%2]},
                         400_000+(8,16,32)[n%3]*(60_000+n%7*3_000)) for n in range(1,91)]+[(91,"ram","RAM",{},1)])
    old={"source_exclusions":["gearvn"],"artifact":"ml/artifacts/old.joblib"}
    with sessions.begin() as db:
        db.add(ModelVersion(id=1,task="price_estimation:ram",version="old",data_mode="live",active=True,metadata_json=old))
    for module,name,value in ((train,"ROOT",tmp_path),(train,"ROOT_ARTIFACTS",tmp_path/"ml"/"artifacts"),(train,"SessionLocal",sessions),(features,"ROOT",tmp_path),
                              (train,"estimators",lambda:{"Linear Regression":LinearRegression(),"Random Forest":RandomForestRegressor(5,random_state=1)})):
        monkeypatch.setattr(module,name,value)
    splits=[]
    lookup,evaluate_=train.lookup_median,train.evaluate
    monkeypatch.setattr(train,"evaluate",lambda y,p:splits.append(set(y.index)) or evaluate_(y,p))
    monkeypatch.setattr(train,"lookup_median",lambda known,rows,category:splits.append(set(known.index)) or lookup(known,rows,category))
    train.run_training("run")
    with sessions() as db:
        assert db.get(TrainingRun,"run").status=="success"
        active,new=db.query(ModelVersion).filter_by(task="price_estimation:ram").order_by(ModelVersion.id)
        assert active.active and active.version=="old" and not new.active and new.metadata_json["quality_pass"]
        config=new.metadata_json
        assert db.get(ModelMetric,(new.id,config["name"],"test")).values==config["metrics"][config["name"]]["test"]
    file=tmp_path/config["artifact"]
    assert json.loads((file.parent/"price_estimation-ram.json").read_text("utf-8"))==config
    # Thứ tự gọi: kiểm định của hai thuật toán, kiểm thử, mốc chung, train, mốc bảng.
    table=pd.read_csv(file.parent/"dataset.csv")
    groups=[set(table.loc[list(rows),"group"]) for rows in (splits[4],splits[0],splits[2])]
    assert len(table)==90 and all(groups) and sum(map(len,groups))==len(set.union(*groups))==table["group"].nunique()
    again=train.fit_regression(table,"ram","again",tmp_path,tmp_path)
    figures=lambda x:(x["name"],x["rows"],x["baseline_test"],x["lookup_test"],x["metrics"][x["name"]]["test"])
    assert figures(again)==figures(config)

    def answer(id_=1,**change):
        with sessions.begin() as db:
            db.get(ModelVersion,1).metadata_json={**config,**change}
        return api.get(f"components/{id_}/estimate").json()
    test=config["metrics"][config["name"]]["test"]
    assert answer()["test_mdape"]==test["mdape"]>0 and 500_000<answer()["estimated_price"]<3_000_000
    assert answer(91)["status"]=="insufficient"  # không có thông số
    assert answer(checksum="0"*64)["status"]==answer(artifact="ml/artifacts/none.joblib")["status"]=="insufficient"
    # Mô hình cũ: không có cột ddr và không có mdape.
    frame,columns=table[["capacity_gb","modules","brand"]],["capacity_gb","modules","brand"]
    saved=train.price_model(LinearRegression(),columns[:2],columns[2:]).fit(frame,table["price"])
    train.joblib.dump(saved,file.parent/"old.joblib")
    found=answer(feature_schema=columns,metrics={config["name"]:{"test":{"mae":1}}},artifact=(file.parent/"old.joblib").relative_to(tmp_path).as_posix(),
                 checksum=train.hashlib.sha256((file.parent/"old.joblib").read_bytes()).hexdigest())
    assert found["status"]=="available" and found["test_mdape"] is None and found["estimated_price"]>0


def test_typical_error_needs_the_same_data_as_the_model(monkeypatch,tmp_path):
    monkeypatch.setattr(features,"ROOT",tmp_path)
    config={"name":"A","dataset_version":"d","metrics":{"A":{"test":{"mdape":12.5}}}}
    assert features.typical_error(config,"ram")==12.5  # chưa có file
    file=tmp_path/"reports"/"evaluation"/"repeated_splits.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({"dataset_version":"d","categories":{"ram":{"methods":{"A":{"mdape":{"mean":20.4}}}}}}),"utf-8")
    assert features.typical_error(config,"ram")==20.4
    assert features.typical_error(config,"cpu")==features.typical_error({**config,"dataset_version":"x"},"ram")==12.5
    assert features.typical_error({"name":"A","metrics":{"A":{"test":{"mae":1}}}},"ram") is None
