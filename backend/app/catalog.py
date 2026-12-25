"""Truy vấn danh mục, giá theo nhà bán lẻ và thống kê thị trường."""
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from pipeline.matching import NOT_NEW
from pipeline.normalization import CATEGORIES, fold
from .database import MODE
from .models import Component, ComponentSpec, DailyPrice, Forecast, Offer, PipelineRun, PriceHistory, Retailer
from .search_query import closest_first, correct, matches, read_query
from .source_rights import reference_only_products, whole_pc_only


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
        "last_observed": latest, "mode": MODE, "has_forecasts": session.scalar(select(Forecast.component_id).where(
            Forecast.is_synthetic == (MODE == "demo")).limit(1)) is not None}


def offer_data(offer: Offer, label: str) -> dict:
    return {"id": offer.id, "retailer": offer.retailer, "retailer_label": label, "price": offer.price,
            "list_price": offer.list_price, "stock": offer.stock, "observed_at": offer.observed_at,
            "url": offer.url, "sku": offer.sku}


def latest_live_batch(session: Session) -> dict:
    """Các giá thực ghi gần nhất từ mọi batch live đã xong, tách khỏi snapshot lưu trữ và dữ liệu demo."""
    query=select(PriceHistory.price,PriceHistory.observed_at,Component.id,Component.name,Component.category,
                 Retailer.label,Offer.url).join(Offer,Offer.id==PriceHistory.offer_id).join(
                     Component,Component.id==PriceHistory.component_id).join(Retailer,Retailer.code==Offer.retailer
                 ).join(PipelineRun,PipelineRun.id==PriceHistory.batch_id).where(
                     PipelineRun.mode=="live",PipelineRun.status.in_(("success","partial")),PriceHistory.is_synthetic.is_(False),Component.active.is_(True)
                 ).order_by(PriceHistory.observed_at.desc(),PriceHistory.id.desc()).limit(12)
    return {"items":[{"price":price,"observed_at":at,"component_id":cid,"name":name,"category":category,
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
           exclude_reference_only: bool=False, sold_alone: bool=False) -> dict:
    offer_scope = [Offer.price.is_not(None), Offer.stock != "out"] if not stock else [Offer.price.is_not(None), Offer.stock == stock]
    if sold_alone:
        offer_scope.append(~whole_pc_only())
    if retailer:
        offer_scope.append(Offer.retailer == retailer)
    discount = 100 * (Offer.list_price - Offer.price) / func.nullif(Offer.list_price,0)
    price = select(Offer.component_id,func.min(Offer.price).label("minimum"),
                   func.count(func.distinct(Offer.retailer)).label("stores"),
                   func.max(discount).label("discount")).where(*offer_scope).group_by(Offer.component_id).subquery()
    conditions = [Component.active.is_(True)]
    if exclude_reference_only:
        conditions.append(~Component.id.in_(reference_only_products()))
    groups, words = read_query(q,category)
    if category:
        conditions.append(Component.category == category)
    elif groups:
        conditions.append(Component.category.in_(groups))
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
    total = session.scalar(total_query.where(*conditions,*matches(words)))
    if not total and words and (fixed := correct(session,words)) != words:
        words = fixed
        total = session.scalar(total_query.where(*conditions,*matches(words)))
    conditions.extend(matches(words))
    order = {
        "price_asc": [price.c.minimum.is_(None), price.c.minimum.asc()],
        "price_desc": [price.c.minimum.desc()],
        "discount": [price.c.discount.desc()],
        "name": [Component.name],
        "featured": [*closest_first(q,words),price.c.stores.desc(),price.c.minimum.is_(None),case((Component.image_url.is_not(None),0),else_=1)],
    }[sort]
    query = join_price(select(Component, ComponentSpec,price.c.minimum,price.c.stores,price.c.discount)).outerjoin(
        ComponentSpec, ComponentSpec.component_id == Component.id).where(*conditions
    ).order_by(*order,Component.id).offset((page-1)*size).limit(size)
    return {"total":total,"page":page,"size":size,"items":[serialize(c,s,p,n or 0,d) for c,s,p,n,d in session.execute(query)]}


def details(session: Session, component_id: int, keep_inactive: bool = False) -> dict:
    component = session.get(Component,component_id)
    if not component or not (component.active or keep_inactive):
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    rows = list(session.execute(select(Offer,Retailer.label,whole_pc_only()).join(Retailer,Retailer.code == Offer.retailer).where(
        Offer.component_id == component_id).order_by(Offer.stock == "out",Offer.price.is_(None),Offer.price,Offer.id)))
    pairs = [(offer,label) for offer,label,_ in rows]
    prices = [offer.price for offer,_ in pairs if offer.price and offer.stock != "out"]
    base = serialize(component,session.get(ComponentSpec,component_id),min(prices,default=None),
                     len({offer.retailer for offer,_ in pairs if offer.price and offer.stock != "out"}))
    base["active"] = component.active
    base["offers"] = [{**offer_data(offer,label),"whole_pc_only":bool(whole)} for offer,label,whole in rows]
    base["average_price"] = round(sum(prices)/len(prices)) if prices else None
    base["maximum_price"] = max(prices, default=None)
    base["historical_min_price"] = session.scalar(select(func.min(PriceHistory.price)).where(
        PriceHistory.component_id==component_id,PriceHistory.is_synthetic.is_(False)))
    return base


def history(session: Session, component_id: int, days: int, mode: Literal["live","demo"], with_previous: bool = False) -> dict:
    """Giá theo ngày trong kỳ. with_previous thêm ngày gần nhất trước kỳ, để biểu đồ có điểm so sánh khi ít ngày ghi nhận."""
    synthetic = mode == "demo"
    query = select(DailyPrice).where(DailyPrice.component_id == component_id, DailyPrice.is_synthetic == synthetic)
    if synthetic:
        query = query.where(~DailyPrice.component_id.in_(reference_only_products()))
    end = session.scalar(select(func.max(DailyPrice.day)).where(DailyPrice.is_synthetic == synthetic))
    previous = []
    if end is not None:
        start = end - timedelta(days=days-1)
        if with_previous:
            previous = list(session.scalars(query.where(DailyPrice.day < start).order_by(DailyPrice.day.desc()).limit(1)))
        query = query.where(DailyPrice.day >= start)
    rows = previous + list(session.scalars(query.order_by(DailyPrice.day)))
    return {"component_id":component_id,"is_synthetic":synthetic,"as_of":end,
            "points":[{"date":r.day,"price":r.price_min,"average":r.price_avg,"observations":r.observations} for r in rows]}


# shortcut: chỉ nhớ trong một tiến trình API, chuyển sang bảng tổng hợp nếu chạy nhiều tiến trình.
moves_cache: dict = {}


def price_moves(session: Session, days: int, category: str | None = None) -> tuple[date | None, dict]:
    """Kết quả của read_moves, chỉ đọc lại khi có giá mới, linh kiện hoặc tin bán thay đổi."""
    version = tuple(session.execute(select(select(func.max(PriceHistory.id)).scalar_subquery(),
                                           select(func.max(Component.updated_at)).scalar_subquery(),
                                           select(func.max(Offer.updated_at)).scalar_subquery())).one())
    found = moves_cache.get((days,category))
    if found is None or found[0] != version:
        if len(moves_cache) >= 16:
            moves_cache.clear()
        found = moves_cache[days,category] = version, read_moves(session,days,category)
    return found[1]


def read_moves(session: Session, days: int, category: str | None = None) -> tuple[date | None, dict]:
    """Giá trong kỳ của từng tin bán, kèm lần ghi nhận gần nhất trước kỳ làm mốc so sánh.
    Chỉ đọc lần đầu, lần cuối và các lần đổi giá, vì phần lớn các ngày giữ nguyên giá. Chỉ giữ tin có từ hai ngày. Giá đổi quá 5 lần thường là giá nhập sai, hàng cũ và hàng trưng bày không đại diện thị trường."""
    synthetic = MODE=="demo"
    end = session.scalar(select(func.max(PriceHistory.observed_at)).where(PriceHistory.is_synthetic == synthetic))
    if end is None:
        return None, {}
    start = datetime.combine(end.date() - timedelta(days=days-1), datetime.min.time())
    earlier = select(PriceHistory.offer_id,func.max(PriceHistory.observed_at).label("at")).where(
        PriceHistory.is_synthetic == synthetic, PriceHistory.observed_at < start).group_by(PriceHistory.offer_id).subquery()
    fields = (PriceHistory.offer_id,PriceHistory.component_id,PriceHistory.observed_at,PriceHistory.price)
    in_order = dict(partition_by=PriceHistory.offer_id,order_by=PriceHistory.observed_at)
    before = select(*fields).join(earlier,(earlier.c.offer_id == PriceHistory.offer_id) & (earlier.c.at == PriceHistory.observed_at)).where(
        PriceHistory.is_synthetic == synthetic).subquery()
    within = select(*fields,func.lag(PriceHistory.price).over(**in_order).label("previous"),func.lead(PriceHistory.price).over(**in_order).label("next")
        ).where(PriceHistory.is_synthetic == synthetic, PriceHistory.observed_at >= start).subquery()
    changed = or_(within.c.previous.is_(None), within.c.next.is_(None), within.c.price != within.c.previous)
    found = []
    for rows,conditions in ((before,[]),(within,[changed])):
        query = select(rows.c.offer_id,Component.id,Component.name,rows.c.observed_at,rows.c.price).join(
            Component,Component.id == rows.c.component_id).where(Component.active.is_(True),*conditions)
        if synthetic:
            query = query.where(~Component.id.in_(reference_only_products()))
        if category:
            query = query.where(Component.category == category)
        found += session.execute(query.order_by(rows.c.observed_at))
    series = {}
    for offer_id,component_id,name,observed,price in found:
        series.setdefault((offer_id,component_id,name),[]).append((observed.date(),price))
    return start.date(), {key:values for key,values in series.items() if values[0][0] != values[-1][0]
                          and values[-1][0] >= start.date() and 0.2 <= values[-1][1]/values[0][1] <= 5 and not NOT_NEW.search(fold(key[2]))}


def trend(session: Session, days: int, category: str | None = None) -> dict:
    """Giá trung bình của cùng một nhóm tin bán qua các ngày. Ngày không ghi nhận dùng giá gần nhất trước đó."""
    start, moves = price_moves(session,days,category)
    if not moves:
        return {"is_synthetic":MODE=="demo","as_of":None,"points":[]}
    seen = select(DailyPrice.day).distinct().where(DailyPrice.is_synthetic == (MODE=="demo"),DailyPrice.day >= start)
    if category:
        seen = seen.join(Component,Component.id == DailyPrice.component_id).where(Component.category == category)
    dates = sorted({day for values in moves.values() for day,_ in values} | set(session.scalars(seen)))
    base = [day for day in dates if day < start][-1:]
    dates = base + [day for day in dates if day >= start]
    totals = dict.fromkeys(dates,0)
    for values in moves.values():
        known, current = dict(values), values[0][1]
        for day in dates:
            current = known.get(day,current)
            totals[day] += current
    return {"is_synthetic":MODE=="demo","as_of":dates[-1],
            "points":[{"date":day,"price":round(total/len(moves)),"observations":len(moves)} for day,total in totals.items()]}


def movers(session: Session, days: int) -> dict:
    """Các linh kiện tăng và giảm giá nhiều nhất, so tại cùng một cửa hàng. Bỏ giá dưới 500 nghìn đồng, thường là phụ kiện hoặc giá tượng trưng."""
    changes = {}
    for (_,component_id,name),values in price_moves(session,days)[1].items():
        (since,first),(_,last) = values[0],values[-1]
        if min(first,last) < 500_000:
            continue
        row = {"id":component_id,"name":name,"change_pct":round((last/first-1)*100,2),"price":last,"since":since}
        if component_id not in changes or abs(row["change_pct"]) > abs(changes[component_id]["change_pct"]):
            changes[component_id] = row
    rows = sorted(changes.values(),key=lambda row:row["change_pct"])
    return {"rising":[row for row in rows[::-1] if row["change_pct"]>0][:8],"falling":[row for row in rows if row["change_pct"]<0][:8],
            "is_synthetic":MODE=="demo"}
