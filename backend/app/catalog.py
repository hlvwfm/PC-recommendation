"""Truy vấn danh mục, giá theo nhà bán lẻ và thống kê thị trường."""
from datetime import date, timedelta
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from pipeline.normalization import CATEGORIES
from .database import MODE
from .models import Component, ComponentSpec, DailyPrice, Offer, PipelineRun, PriceHistory, Retailer
from .source_rights import reference_only_products


def usable_offer():
    return (Offer.price.is_not(None), Offer.stock != "out")


def summary(session: Session) -> dict:
    categories = dict(session.execute(select(Component.category, func.count()).where(
        Component.active.is_(True)).group_by(Component.category)).all())
    enabled = session.scalar(select(func.count(func.distinct(Offer.retailer))).where(*usable_offer()))
    latest = session.scalar(select(func.max(Offer.observed_at)))
    counted = select(func.count()).select_from(PriceHistory).where(PriceHistory.is_synthetic == (MODE == "demo"))
    if MODE == "demo":
        counted = counted.where(~PriceHistory.component_id.in_(reference_only_products()))
    return {"components": sum(categories.values()), "retailers": enabled, "categories": [
        {"code": key, "label": label, "count": categories.get(key,0)} for key,label in CATEGORIES.items()
    ], "price_records": session.scalar(counted),
        "last_observed": latest, "mode": MODE}


def offer_data(offer: Offer, label: str) -> dict:
    return {"id": offer.id, "retailer": offer.retailer, "retailer_label": label, "price": offer.price,
            "list_price": offer.list_price, "stock": offer.stock, "observed_at": offer.observed_at,
            "url": offer.url, "sku": offer.sku}


def latest_live_batch(session: Session) -> dict:
    """Trả giá thực đã ghi theo batch, tách khỏi snapshot lưu trữ và dữ liệu demo."""
    run=session.scalar(select(PipelineRun).where(PipelineRun.mode=="live",PipelineRun.snapshots>0,
        PipelineRun.status.in_(("success","partial"))).order_by(PipelineRun.ended_at.desc(),PipelineRun.id.desc()).limit(1))
    if not run:
        return {"batch":None,"items":[]}
    query=select(PriceHistory.price,PriceHistory.observed_at,Component.id,Component.name,Component.category,
                 Retailer.label,Offer.url).join(Offer,Offer.id==PriceHistory.offer_id).join(
                     Component,Component.id==PriceHistory.component_id).join(Retailer,Retailer.code==Offer.retailer
                 ).where(PriceHistory.batch_id==run.id,PriceHistory.is_synthetic.is_(False),Component.active.is_(True)
                 ).order_by(PriceHistory.observed_at.desc(),PriceHistory.id.desc()).limit(12)
    return {"batch":{"id":run.id,"status":run.status,"ended_at":run.ended_at,"snapshots":run.snapshots},
        "items":[{"price":price,"observed_at":at,"component_id":cid,"name":name,"category":category,
                  "retailer":label,"url":url} for price,at,cid,name,category,label,url in session.execute(query)]}


def serialize(component: Component, specs: ComponentSpec | None, price: int | None, stores: int = 0, discount: float | None = None) -> dict:
    return {"id": component.id, "name": component.name, "category": component.category, "brand": component.brand,
            "model": component.model, "image_url": component.image_url, "min_price": price,
            "retailer_count": stores, "specs": specs.values if specs else {},
            "discount_pct": round(float(discount),1) if discount else None}


def search(session: Session, *, q: str = "", category: str | None = None, brand: str | None = None,
           retailer: str | None = None, stock: str | None = None, min_price: int | None = None,
           max_price: int | None = None, socket: str | None=None, ddr: str | None=None,
           min_capacity: int | None=None, sort: str = "featured", page: int = 1, size: int = 24,
           exclude_reference_only: bool=False) -> dict:
    offer_scope = [Offer.price.is_not(None), Offer.stock != "out"] if not stock else [Offer.price.is_not(None), Offer.stock == stock]
    if retailer:
        offer_scope.append(Offer.retailer == retailer)
    discount = 100 * (Offer.list_price - Offer.price) / func.nullif(Offer.list_price,0)
    price = select(Offer.component_id,func.min(Offer.price).label("minimum"),
                   func.count(func.distinct(Offer.retailer)).label("stores"),
                   func.max(discount).label("discount")).where(*offer_scope).group_by(Offer.component_id).subquery()
    conditions = [Component.active.is_(True)]
    if exclude_reference_only:
        conditions.append(~Component.id.in_(reference_only_products()))
    if q.strip():
        for token in q.split()[:12]:
            conditions.append(Component.name.icontains(token, autoescape=True))
    if category:
        conditions.append(Component.category == category)
    if brand:
        conditions.append(Component.brand == brand)
    spec_conditions=[]
    if socket:
        spec_conditions.append(ComponentSpec.values["socket"].as_string()==socket.upper())
    if ddr:
        spec_conditions.append(ComponentSpec.values["ddr"].as_string()==ddr.upper())
    if min_capacity:
        key="vram_gb" if category=="gpu" else "capacity_gb"
        spec_conditions.append(ComponentSpec.values[key].as_integer()>=min_capacity)
    if spec_conditions:
        conditions.append(Component.id.in_(select(ComponentSpec.component_id).where(*spec_conditions)))
    if retailer or stock:
        conditions.append(price.c.minimum.is_not(None))
    if min_price is not None:
        conditions.append(price.c.minimum >= min_price)
    if max_price is not None:
        conditions.append(price.c.minimum <= max_price)
    join_price = lambda statement: statement.outerjoin(price, price.c.component_id == Component.id)
    total_query = select(func.count()).select_from(Component)
    if retailer or stock or min_price is not None or max_price is not None:
        total_query = join_price(total_query)
    total = session.scalar(total_query.where(*conditions))
    order = {
        "price_asc": [price.c.minimum.is_(None), price.c.minimum.asc()],
        "price_desc": [price.c.minimum.desc()],
        "discount": [price.c.discount.desc()],
        "name": [Component.name],
        "featured": [price.c.stores.desc(),price.c.minimum.is_(None),case((Component.image_url.is_not(None),0),else_=1)],
    }[sort]
    query = join_price(select(Component, ComponentSpec,price.c.minimum,price.c.stores,price.c.discount)).outerjoin(
        ComponentSpec, ComponentSpec.component_id == Component.id).where(*conditions
    ).order_by(*order,Component.id).offset((page-1)*size).limit(size)
    return {"total":total,"page":page,"size":size,"items":[serialize(c,s,p,n or 0,d) for c,s,p,n,d in session.execute(query)]}


def details(session: Session, component_id: int) -> dict:
    component = session.get(Component,component_id)
    if not component or not component.active:
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    pairs = list(session.execute(select(Offer,Retailer.label).join(Retailer,Retailer.code == Offer.retailer).where(
        Offer.component_id == component_id).order_by(Offer.stock == "out",Offer.price.is_(None),Offer.price,Offer.id)))
    prices = [offer.price for offer,_ in pairs if offer.price and offer.stock != "out"]
    base = serialize(component,session.get(ComponentSpec,component_id),min(prices,default=None),
                     len({offer.retailer for offer,_ in pairs}))
    base["offers"] = [offer_data(offer,label) for offer,label in pairs]
    base["average_price"] = round(sum(prices)/len(prices)) if prices else None
    base["maximum_price"] = max(prices, default=None)
    base["historical_min_price"] = session.scalar(select(func.min(PriceHistory.price)).where(
        PriceHistory.component_id==component_id,PriceHistory.is_synthetic.is_(False)))
    return base


def history(session: Session, component_id: int, days: int, mode: Literal["live","demo"]) -> dict:
    synthetic = mode == "demo"
    query = select(DailyPrice).where(DailyPrice.component_id == component_id, DailyPrice.is_synthetic == synthetic)
    if synthetic:
        query = query.where(~DailyPrice.component_id.in_(reference_only_products()))
    end = session.scalar(select(func.max(DailyPrice.day)).where(DailyPrice.is_synthetic == synthetic))
    if end is not None:
        query = query.where(DailyPrice.day >= end - timedelta(days=days-1))
    rows = list(session.scalars(query.order_by(DailyPrice.day)))
    return {"component_id":component_id,"is_synthetic":synthetic,"as_of":end,
            "points":[{"date":r.day,"price":r.price_min,"average":r.price_avg,"observations":r.observations} for r in rows]}


def trend(session: Session, days: int, category: str | None = None) -> dict:
    synthetic = MODE=="demo"
    end = session.scalar(select(func.max(DailyPrice.day)).where(DailyPrice.is_synthetic == synthetic))
    query = select(DailyPrice.day,func.round(func.avg(DailyPrice.price_min)),func.count()).join(
        Component,Component.id == DailyPrice.component_id).where(DailyPrice.is_synthetic == synthetic, Component.active.is_(True))
    if synthetic:
        query=query.where(~DailyPrice.component_id.in_(reference_only_products()))
    if end is not None:
        query = query.where(DailyPrice.day >= end-timedelta(days=days-1))
    if category:
        query = query.where(Component.category==category)
    rows = list(session.execute(query.group_by(DailyPrice.day).order_by(DailyPrice.day)))
    return {"is_synthetic":synthetic,"as_of":end,"points":[{"date":d,"price":int(p),"observations":n} for d,p,n in rows]}
