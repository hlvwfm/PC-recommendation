"""API công khai cho giá, danh mục và đề xuất."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from ml.forecast import get_forecast
from pipeline.normalization import CATEGORIES
from recommendation.compatibility import doubtful_pair, evaluate
from recommendation.performance import cpu_family, cpu_game, cpu_multi, gpu_points
from recommendation.service import BuildRequest, RecommendRequest, ReplaceRequest, pricing, recommendations, replacements, suitable
from . import catalog
from .auth import Db
from .database import MODE
from .models import Component, RecommendationRecord, Retailer

router = APIRouter(tags=["Thị trường"])


@router.get("/categories")
def categories(db:Db) -> list:
    return catalog.summary(db)["categories"]


@router.get("/brands")
def brands(db:Db,category:str|None=None) -> list:
    query=select(Component.brand).distinct().where(Component.active.is_(True),Component.brand.is_not(None))
    if category:
        query=query.where(Component.category==category)
    return list(db.scalars(query.order_by(Component.brand).limit(250)))


@router.get("/retailers")
def retailers(db:Db) -> list:
    return [{"code":r.code,"label":r.label,"website":r.website} for r in db.scalars(select(Retailer).order_by(Retailer.label))]


@router.get("/components")
def components(db:Db,q:Annotated[str,Query(max_length=125)]="",
               category:Annotated[str|None,Query(max_length=20)]=None,
               brand:Annotated[str|None,Query(max_length=80)]=None,
               retailer:Annotated[str|None,Query(max_length=30)]=None,
               stock:Literal["in","out","unknown"]|None=None,
               min_price:Annotated[int|None,Query(ge=0,le=10**10)]=None,
               max_price:Annotated[int|None,Query(ge=0,le=10**10)]=None,
               socket:Annotated[str|None,Query(max_length=24)]=None,
               ddr:Literal["DDR3","DDR4","DDR5"]|None=None,
               min_capacity:Annotated[int|None,Query(ge=1,le=32768)]=None,
               sort:Literal["featured","price_asc","price_desc","discount","name"]="featured",
               page:Annotated[int,Query(ge=1,le=2000)]=1,
               size:Annotated[int,Query(ge=1,le=80)]=24) -> dict:
    if min_price is not None and max_price is not None and min_price>max_price:
        raise HTTPException(422,"Khoảng giá tối thiểu lớn hơn giá tối đa.")
    return catalog.search(db,q=q,category=category,brand=brand,retailer=retailer,stock=stock,
                          min_price=min_price,max_price=max_price,socket=socket,ddr=ddr,
                          min_capacity=min_capacity,sort=sort,page=page,size=size)


@router.get("/components/{component_id}")
def component(component_id:int,db:Db) -> dict:
    return catalog.details(db,component_id)


@router.get("/prices/{component_id}")
def retailer_prices(component_id:int,db:Db) -> list:
    return catalog.details(db,component_id)["offers"]


@router.get("/prices/{component_id}/history")
def price_history(component_id:int,db:Db,days:Annotated[int,Query(ge=1,le=180)]=30,
                  mode:Literal["demo","live"]|None=None) -> dict:
    catalog.details(db,component_id)
    if mode=="demo" and MODE=="live":
        raise HTTPException(404,"Dữ liệu mô phỏng chỉ có trong chế độ demo.")
    return catalog.history(db,component_id,days,mode or MODE,with_previous=True)


@router.get("/forecasts/{component_id}")
def forecasting(component_id:int,db:Db) -> dict:
    catalog.details(db,component_id)
    return get_forecast(db,component_id)


@router.get("/analytics/summary")
def market_summary(db:Db) -> dict:
    return catalog.summary(db)


@router.get("/analytics/live-batch")
def latest_live_batch(db:Db) -> dict:
    return catalog.latest_live_batch(db)


@router.get("/analytics/trend")
def market_trend(db:Db,days:Annotated[int,Query(ge=7,le=180)]=30,category:str|None=None) -> dict:
    return catalog.trend(db,days,category)


@router.get("/analytics/movers")
def movers(db:Db,days:Annotated[int,Query(ge=7,le=90)]=30) -> dict:
    return catalog.movers(db,days)


class CompareRequest(BaseModel):
    component_ids: list[int] = Field(min_length=2,max_length=4)


@router.post("/comparisons")
def compare(body:CompareRequest,db:Db) -> dict:
    if len(set(body.component_ids))!=len(body.component_ids):
        raise HTTPException(422,"Chọn các linh kiện khác nhau.")
    products=[catalog.details(db,id) for id in body.component_ids]
    if len({p["category"] for p in products})!=1:
        raise HTTPException(422,"Hãy chọn linh kiện cùng danh mục.")
    return {"items":products}


@router.post("/compatibility")
def compatibility(body:BuildRequest,db:Db) -> dict:
    return pricing(db,body,reopen=True)


@router.post("/recommendations")
def recommend(body:RecommendRequest,db:Db) -> dict:
    result=recommendations(db,body)
    db.add(RecommendationRecord(request_data=body.model_dump(),options={"builds":[{"title":b["title"],
        "total":b["total"],"ids":[p["id"] for p in b["items"]]} for b in result["builds"]]}))
    db.commit()
    return result


@router.post("/recommendations/replacements")
def replace_part(body:ReplaceRequest,db:Db) -> dict:
    return replacements(db,body)


class UpgradeRequest(BuildRequest):
    category: str = Field(max_length=20)
    upgrade_budget: int = Field(gt=0,le=2_000_000_000)


# Quy tắc phải biết chắc khi đổi nhóm này. Thiếu thông số thì linh kiện mới có thể không lắp được.
MUST_KNOW={"cpu":("socket","cooler_socket"),"mainboard":("socket","ddr"),"ram":("ddr",),"cooler":("cooler_socket",)}
UPGRADE_FIELD={"ram":"capacity_gb","ssd":"capacity_gb","hdd":"capacity_gb","psu":"wattage"}


def upgrade_score(item:dict) -> tuple:
    """Điểm để so linh kiện cũ và mới. Nhóm không có điểm trả tuple rỗng và xếp từ mẫu đắt nhất trong ngân sách."""
    if item["category"]=="cpu":
        return cpu_game(item),cpu_multi(item)
    if item["category"]=="gpu":
        return (gpu_points(item),)
    if item["category"] in UPGRADE_FIELD:
        return (item["specs"].get(UPGRADE_FIELD[item["category"]],0)*item.get("quantity",1),)
    return ()


@router.post("/recommendations/upgrades")
def upgrades(body:UpgradeRequest,db:Db) -> dict:
    before=pricing(db,body)
    if body.category not in CATEGORIES:
        raise HTTPException(422,"Danh mục nâng cấp không hợp lệ.")
    old=[item for item in before["items"] if item["category"]==body.category]
    old_ids={item["id"] for item in old}
    kept=[item for item in before["items"] if item["id"] not in old_ids]
    retained=[item for item in body.items if item.component_id not in old_ids]
    floor=upgrade_score(old[0]) if old else None
    pool=[(upgrade_score(item),item) for item in catalog.search(db,category=body.category,max_price=body.upgrade_budget,sort="price_asc",size=2000,sold_alone=True)["items"]
          if item["id"] not in old_ids and suitable(item) and (body.category!="cpu" or cpu_family(item["name"])[0]!="other")]
    choices,shown=[],set()
    for score,candidate in sorted(pool,key=lambda pair:(-sum(pair[0]),pair[1]["min_price"]*(1 if pair[0] else -1))):
        # Bản nâng cấp phải mạnh hơn và không kém ở mặt nào. Mỗi mức hiệu năng chỉ giới thiệu mẫu rẻ nhất.
        if score in shown or floor and (not all(floor) or sum(score)<=sum(floor) or any(x<y for x,y in zip(score,floor))):
            continue
        fit=evaluate([*kept,{**candidate,"quantity":1,"price":candidate["min_price"]}],None)
        parts={item["category"]:item for item in fit["items"]}
        # Mua nguồn mới thì phải đạt mức nguồn đề nghị cho card, giống phần gợi ý cấu hình.
        if (fit["status"]=="incompatible"
                or body.category=="psu" and any(rule["key"]=="psu_recommended" and rule["status"]=="warning" for rule in fit["checks"])
                or any(rule["status"]=="unknown" and rule["key"] in MUST_KNOW.get(body.category,()) for rule in fit["checks"])
                or body.category in {"cpu","mainboard"} and {"cpu","mainboard"}<=parts.keys() and doubtful_pair(parts["cpu"],parts["mainboard"])):
            continue
        after=pricing(db,BuildRequest(items=[*retained,{"component_id":candidate["id"]}]))
        # CPU mới không có đồ họa tích hợp thì bộ máy không có card rời sẽ không xuất được hình.
        if after["status"]!="incompatible" and set(after["missing"])<=set(before["missing"]):
            choices.append({"component":candidate,"cost":candidate["min_price"],"after":after,
                            "improvement_metric":"performance" if body.category in {"cpu","gpu"} else UPGRADE_FIELD.get(body.category)})
            if score:
                shown.add(score)
        if len(choices)==3:
            break
    return {"before":before,"choices":choices,"message":None if choices else "Chưa tìm thấy phương án nâng cấp phù hợp với dữ liệu hiện có."}
