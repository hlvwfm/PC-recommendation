"""API công khai cho giá, danh mục và đề xuất."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ml.forecast import get_forecast
from pipeline.normalization import CATEGORIES
from recommendation.service import BuildRequest, RecommendRequest, pricing, recommendations
from . import catalog
from .auth import Db
from .database import MODE
from .models import Component, RecommendationRecord, Retailer
from .source_rights import reference_only_products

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
    return catalog.history(db,component_id,days,mode or MODE)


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
    from .models import DailyPrice
    from datetime import timedelta
    synthetic=MODE=="demo"
    latest=db.scalar(select(func.max(DailyPrice.day)).where(DailyPrice.is_synthetic==synthetic))
    if not latest:
        return {"rising":[],"falling":[],"is_synthetic":synthetic}
    query=select(DailyPrice.component_id,DailyPrice.day,DailyPrice.price_min).where(
        DailyPrice.is_synthetic==synthetic,DailyPrice.day>=latest-timedelta(days=days-1))
    if synthetic:
        query=query.where(~DailyPrice.component_id.in_(reference_only_products()))
    rows=list(db.execute(query.order_by(DailyPrice.day)))
    series={}
    for component_id,day,price in rows:
        info=series.setdefault(component_id,[price,price,day])
        if info[2]!=day:
            info[1]=price
    changes=[(cid,round((end/start-1)*100,2),end) for cid,(start,end,_) in series.items() if start!=end]
    build=lambda rows:[dict(id=cid,name=db.get(Component,cid).name,change_pct=change,price=last)
                       for cid,change,last in rows if db.get(Component,cid).active]
    rising=sorted((x for x in changes if x[1]>0),key=lambda x:-x[1])[:8]
    falling=sorted((x for x in changes if x[1]<0),key=lambda x:x[1])[:8]
    return {"rising":build(rising),"falling":build(falling),"is_synthetic":synthetic}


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
    return pricing(db,body)


@router.post("/recommendations")
def recommend(body:RecommendRequest,db:Db) -> dict:
    result=recommendations(db,body)
    db.add(RecommendationRecord(request_data=body.model_dump(),options={"builds":[{"title":b["title"],
        "total":b["total"],"ids":[p["id"] for p in b["items"]]} for b in result["builds"]]}))
    db.commit()
    return result


class UpgradeRequest(BuildRequest):
    category: str = Field(max_length=20)
    upgrade_budget: int = Field(gt=0,le=2_000_000_000)


@router.post("/recommendations/upgrades")
def upgrades(body:UpgradeRequest,db:Db) -> dict:
    before=pricing(db,body)
    if body.category not in CATEGORIES:
        raise HTTPException(422,"Danh mục nâng cấp không hợp lệ.")
    old_ids={item["id"] for item in before["items"] if item["category"]==body.category}
    retained=[item for item in body.items if item.component_id not in old_ids]
    pool=catalog.search(db,category=body.category,max_price=body.upgrade_budget,sort="price_desc",size=45)["items"]
    choices=[]
    score_key={"cpu":"cores","gpu":"vram_gb","ram":"capacity_gb","ssd":"capacity_gb","hdd":"capacity_gb"}.get(body.category)
    old=next((i for i in before["items"] if i["category"]==body.category),None)
    ranked=sorted(pool,key=lambda item:-(item["specs"].get(score_key,0) if score_key else len(item["specs"])))
    for candidate in ranked:
        if candidate["id"] in old_ids:
            continue
        if old and score_key and candidate["specs"].get(score_key,0)<=old["specs"].get(score_key,0):
            continue
        after=pricing(db,BuildRequest(items=[*retained,{"component_id":candidate["id"]}]))
        if after["status"]!="incompatible":
            choices.append({"component":candidate,"cost":candidate["min_price"],"after":after,"improvement_metric":score_key})
        if len(choices)==3:
            break
    return {"before":before,"choices":choices,"message":None if choices else "Chưa tìm thấy phương án nâng cấp phù hợp với dữ liệu hiện có."}
