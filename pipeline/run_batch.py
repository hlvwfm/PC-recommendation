"""ETL lưu snapshot Bronze, chuẩn hóa Silver và cập nhật giá Gold."""
import argparse
import csv
import json
import logging
import os
import random
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from time import perf_counter

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.mysql import insert

from backend.app.database import MODE, ROOT, SessionLocal, engine
from backend.app.models import (Alert, Brand, Category, Component, ComponentSpec, DailyPrice, Notification,
                                Offer, PipelineRun, PipelineStep, PriceHistory, QualityLog, RawRecord, Retailer, StagingComponent)
from backend.app.source_rights import reference_only_products
from .extract import extract_archives, extract_live
from .matching import populate_candidates
from .normalization import CATEGORIES, SOURCES, excluded_product, normalize

log = logging.getLogger(__name__)


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def queue(source: str, mode: str) -> str:
    batch_id = uuid.uuid4().hex
    with SessionLocal.begin() as session:
        session.add(PipelineRun(id=batch_id, source=source, mode=mode, status="pending"))
    return batch_id


def live_products(session, source: str) -> list[tuple[str, str]]:
    limit=max(1,min(50,int(os.getenv("LIVE_BATCH_LIMIT","20"))))
    checked=select(func.max(PriceHistory.observed_at)).join(PipelineRun,PipelineRun.id==PriceHistory.batch_id).where(
        PriceHistory.offer_id==Offer.id, PriceHistory.is_synthetic.is_(False), PipelineRun.mode=="live"
    ).correlate(Offer).scalar_subquery()
    query=select(Offer.url,Component.category).join(Component,Component.id==Offer.component_id).where(
        Offer.retailer==source,Component.active.is_(True),Offer.price.is_not(None)
    ).order_by(checked.is_not(None),checked.asc(),Offer.stock=="out",Offer.observed_at.desc(),Offer.id)
    return list(session.execute(query.limit(limit)).tuples())


def snapshot(batch_id: str, source: str, pairs: list[tuple[dict, dict]]) -> Path:
    path = ROOT / "data" / "raw" / source / now().date().isoformat() / (batch_id + ".jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as output:
        for raw, extra in pairs:
            output.write(json.dumps({"raw": raw, "legacy_specs": extra}, ensure_ascii=False) + "\n")
    os.replace(temporary, path)
    return path.relative_to(ROOT)


def grouped_specs(rows: list[dict], existing: dict, provenance: dict) -> tuple[dict, dict]:
    """Giữ giá trị có nguồn nhất quán và bỏ trống thuộc tính mâu thuẫn."""
    values = existing.copy()
    sources = provenance.copy()
    grouped = defaultdict(dict)
    for row in rows:
        for key, value in row["specs"].items():
            grouped[key][json.dumps(value, ensure_ascii=False)] = row["url"]
    for key, observations in grouped.items():
        if key in values:
            observations.setdefault(json.dumps(values[key], ensure_ascii=False), sources.get(key))
        if len(observations) == 1 and sources.get(key) != "conflict":
            value, url = next(iter(observations.items()))
            values[key], sources[key] = json.loads(value), url
        else:
            values.pop(key, None)
            sources[key] = "conflict"
    return values, sources


def aggregate(session, synthetic: bool) -> None:
    day = func.date(PriceHistory.observed_at)
    query = select(
        PriceHistory.component_id, PriceHistory.is_synthetic, day,
        func.min(PriceHistory.price),
        func.round(func.avg(PriceHistory.price)), func.count(),
    ).where(PriceHistory.is_synthetic == synthetic).group_by(PriceHistory.component_id, PriceHistory.is_synthetic, day)
    stmt = insert(DailyPrice).from_select(["component_id","is_synthetic","day","price_min","price_avg","observations"], query)
    session.execute(stmt.on_duplicate_key_update(price_min=stmt.inserted.price_min,
                                                 price_avg=stmt.inserted.price_avg,
                                                 observations=stmt.inserted.observations))


def store_observations(session, rows: list[dict]) -> int:
    count = 0
    for i in range(0, len(rows), 400):
        batch = insert(PriceHistory).values(rows[i:i+400]).prefix_with("IGNORE")
        count += session.execute(batch).rowcount
    return count


def evaluate_alerts(session) -> None:
    alerts = session.scalars(select(Alert).where(Alert.active.is_(True)).with_for_update())
    for alert in list(alerts):
        query = select(func.min(Offer.price)).where(Offer.component_id == alert.component_id, Offer.stock != "out")
        if alert.retailer:
            query = query.where(Offer.retailer == alert.retailer)
        price = session.scalar(query)
        triggered = price is not None and price <= alert.target
        if triggered and not alert.triggered:
            component = session.get(Component, alert.component_id)
            session.add(Notification(user_id=alert.user_id, text=f"{component.name[:180]} đã đạt giá mục tiêu ({price:,} ₫)."))
        alert.triggered = triggered


def store_rows(session, run: PipelineRun, source_records: dict) -> None:
    session.execute(insert(Category).values([{"code":k,"label":v} for k,v in CATEGORIES.items()]).prefix_with("IGNORE"))
    session.execute(insert(Retailer).values([{"code":k,"label":v[0],"website":v[1],"enabled":False} for k,v in SOURCES.items()]).prefix_with("IGNORE"))
    observations = []
    seen_offers = {row.url_key:row for row in session.scalars(select(Offer))}
    catalog = {row.match_key:row for row in session.scalars(select(Component))}
    for row in catalog.values():
        if row.active and excluded_product(row.name):
            row.active = False
    specs_by_id = {row.component_id:row for row in session.scalars(select(ComponentSpec))}
    existing_by_id = {row.id:row for row in catalog.values()}
    grouped = defaultdict(list)
    staged = []
    for source, pairs in source_records.items():
        quality = Counter()
        path = snapshot(run.id, source, pairs)
        session.merge(RawRecord(batch_id=run.id, source=source, relative_path=path.as_posix(), count=len(pairs)))
        run.records += len(pairs)
        for index,(raw, extra) in enumerate(pairs,start=1):
            normalized, error = normalize(raw, extra)
            if error:
                quality[error] += 1
                run.invalid += 1
                staged.append(dict(batch_id=run.id,source=source,line_number=index,issues=error,
                                   payload={"name":raw.get("product_name") or extra.get("product_name"),
                                            "url":raw.get("url") or extra.get("product_url")}))
                continue
            run.valid += 1
            if not normalized["price"]:
                quality["missing_price"] += 1
            previous = seen_offers.get(normalized["url_key"])
            identity = normalized["match_key"]
            if previous:
                prior_component = existing_by_id[previous.component_id]
                if run.mode=="live":
                    normalized["category"]=prior_component.category
                    normalized["specs"]={}
                if prior_component.category == normalized["category"]:
                    identity = prior_component.match_key
            grouped[identity].append(normalized)
        for issue, count in quality.items():
            session.add(QualityLog(batch_id=run.id, source=source, issue=issue, count=count))

    catalog_by_id = {component.id:component for component in catalog.values()}
    missing = {}
    for key, rows in grouped.items():
        if key not in catalog:
            row = rows[0]
            missing[key] = Component(match_key=key, name=row["name"], category=row["category"], brand=row["brand"],
                                     model=row["model"], image_url=row["image_url"])
    session.add_all(missing.values())
    names=sorted({row["brand"] for rows in grouped.values() for row in rows if row["brand"]})
    if names:
        session.execute(insert(Brand).values([{"name":name} for name in names]).prefix_with("IGNORE"))
    for index in range(0,len(staged),300):
        session.execute(insert(StagingComponent).values(staged[index:index+300]).prefix_with("IGNORE"))
    session.flush()
    catalog.update(missing)
    catalog_by_id.update({component.id:component for component in missing.values()})

    to_observe = []
    reassigned = set()
    for key, rows in grouped.items():
        component = catalog[key]
        previous = specs_by_id.get(component.id)
        refresh_specs = run.mode in {"archive","demo"} and run.source=="all" and previous and previous.provenance.get("_parser")!="4"
        values, sources = grouped_specs(rows, previous.values if previous and not refresh_specs else {},
                                        previous.provenance if previous and not refresh_specs else {})
        if run.mode in {"archive","demo"} and run.source=="all":
            sources["_parser"]="4"
        if component.category == "cooler" and "radiator_mm" in values and not any("radiator_mm" in row["specs"] for row in rows) and "Tản khí" in values.get("type",""):
            values.pop("radiator_mm",None)
            sources.pop("radiator_mm",None)
        if not previous:
            session.add(ComponentSpec(component_id=component.id, values=values, provenance=sources))
        elif previous.values != values or previous.provenance != sources:
            previous.values, previous.provenance = values, sources
        for row in rows:
            offer = seen_offers.get(row["url_key"])
            if not offer:
                offer = Offer(component_id=component.id, retailer=row["source"], url=row["url"], url_key=row["url_key"])
                session.add(offer)
                seen_offers[offer.url_key] = offer
                run.inserted += 1
            elif offer.component_id != component.id and catalog_by_id[offer.component_id].category != component.category:
                reassigned.update((offer.component_id,component.id))
                session.execute(update(PriceHistory).where(PriceHistory.offer_id==offer.id).values(component_id=component.id))
                offer.component_id = component.id
                run.updated += 1
            actual_component = catalog_by_id[offer.component_id]
            if not actual_component.image_url and row["image_url"]:
                actual_component.image_url = row["image_url"]
            if not offer.observed_at or (row["observed_at"] and row["observed_at"] >= offer.observed_at):
                old = (offer.sku, offer.price, offer.list_price, offer.stock, offer.observed_at)
                new = (row["sku"] or offer.sku, row["price"], row["list_price"], row["stock"], row["observed_at"])
                if offer.id and old != new:
                    run.updated += 1
                offer.sku, offer.price, offer.list_price, offer.stock, offer.observed_at = new
            if row["price"] and row["observed_at"]:
                to_observe.append((offer,row["observed_at"],row["price"]))
    session.flush()
    for offer, observed, price in to_observe:
        observations.append(dict(component_id=offer.component_id, offer_id=offer.id, batch_id=run.id,
                                 price=price, observed_at=observed, is_synthetic=False))
    run.snapshots += store_observations(session, observations)
    if reassigned:
        session.execute(delete(DailyPrice).where(DailyPrice.component_id.in_(reassigned)))
        session.execute(update(Component).where(Component.id.in_(reassigned),
                        ~select(Offer.id).where(Offer.component_id==Component.id).exists()).values(active=False))
        aggregate(session, True)
    aggregate(session, False)
    populate_candidates(session)
    evaluate_alerts(session)


def seed_demo(session, run: PipelineRun) -> None:
    """Sinh lịch sử 120 ngày riêng cho các linh kiện có giá quan sát."""
    current = now().replace(hour=12, minute=0, second=0)
    last_by_component = dict(session.execute(select(PriceHistory.component_id,func.max(PriceHistory.observed_at))
                            .where(PriceHistory.is_synthetic.is_(True)).group_by(PriceHistory.component_id)).all())
    selection = select(Offer, Component.category).join(Component, Component.id == Offer.component_id).where(
        Offer.price.is_not(None), Offer.stock != "out", Component.active.is_(True),
        ~Component.id.in_(reference_only_products())).order_by(Offer.id)
    counts, chosen = Counter(), set()
    observations = []
    for offer, category in session.execute(selection):
        if counts[category] >= 25 or offer.component_id in chosen:
            continue
        counts[category] += 1
        chosen.add(offer.component_id)
        last_seed = last_by_component.get(offer.component_id)
        steps = min(120,(current.date()-last_seed.date()).days) if last_seed else 120
        for i in range(steps - 1, -1, -1):
            day = current - timedelta(days=i)
            sequence = day.date().toordinal()
            rng = random.Random(offer.id * 65537 + sequence)
            scale = 1 + ((sequence % 28)-14)*0.003 + (rng.random()-0.5)*0.04 - (0.10 if sequence%18 in (0,1) else 0)
            observations.append(dict(component_id=offer.component_id, offer_id=offer.id, batch_id=run.id,
                                     price=max(1000,round(offer.price*scale/1000)*1000), observed_at=day, is_synthetic=True))
    run.snapshots += store_observations(session, observations)
    if observations:
        aggregate(session, True)


def run_batch(source: str = "all", mode: str = MODE, batch_id: str | None = None) -> str:
    """Chạy lại snapshot đã có mà không nhân đôi quan sát."""
    requested = list(SOURCES) if source == "all" else [source]
    batch_id = batch_id or queue(source, mode)
    locked = False
    with engine.connect() as connection:
        try:
            locked = bool(connection.scalar(text("SELECT GET_LOCK('pc_insight_ai:batch', 0)")))
            if not locked:
                if mode == "archive":
                    raise RuntimeError("Đang có batch khác chạy. Hãy thử lại sau.")
                return batch_id
            with SessionLocal.begin() as session:
                run = session.get(PipelineRun, batch_id)
                if run is None or run.status != "pending":
                    return batch_id
                run.status, run.started_at = "running", now()
            extracted, source_errors, live_results = {}, [], {}
            started=perf_counter()
            if mode=="manual":
                with (ROOT/"data"/"manual"/f"{batch_id}.csv").open(encoding="utf-8-sig",newline="") as source_file:
                    extracted={"manual":[(row,{}) for row in csv.DictReader(source_file)]}
            elif mode in {"archive", "demo"}:
                extracted = extract_archives(requested)
            else:
                with SessionLocal() as session:
                    for code in requested:
                        config = session.get(Retailer, code)
                        if not config or not config.enabled:
                            continue
                        urls=live_products(session,code)
                        try:
                            extracted[code], details = extract_live(code, urls)
                            live_results[code]=details
                            if details["extracted"]<details["selected"] or not details["selected"]:
                                source_errors.append(f"{code}: đọc được giá từ {details['extracted']}/{details['selected']} trang đã chọn")
                        except Exception as exc:
                            live_results[code]={"selected":len(urls),"error":type(exc).__name__}
                            source_errors.append(f"{code}: {exc}" if isinstance(exc,RuntimeError) else
                                                 f"{code}: {type(exc).__name__}")
                if not live_results:
                    raise RuntimeError("Chưa có nguồn đã bật hoặc không nguồn nào cung cấp được dữ liệu.")
            extraction_ms=round(1000*(perf_counter()-started))
            with SessionLocal.begin() as session:
                run = session.get(PipelineRun, batch_id)
                session.merge(PipelineStep(batch_id=batch_id,step="extract",status="partial" if source_errors else "success",
                                           duration_ms=extraction_ms,metadata_json={"sources":list(extracted),"live_results":live_results}))
                started=perf_counter()
                store_rows(session, run, extracted)
                if mode == "demo":
                    seed_demo(session, run)
                run.ended_at = now()
                run.status = ("partial" if run.valid and source_errors else "failed" if not run.valid else "success")
                run.error = "; ".join(source_errors) or None
                session.merge(PipelineStep(batch_id=batch_id,step="transform_and_load",status=run.status,
                                           duration_ms=round(1000*(perf_counter()-started)),
                                           metadata_json={"valid":run.valid,"invalid":run.invalid,"snapshots":run.snapshots}))
        except Exception as exc:
            log.exception("Batch %s lỗi", batch_id)
            with SessionLocal.begin() as session:
                run = session.get(PipelineRun, batch_id)
                run.status, run.ended_at = "failed", now()
                run.error = str(exc)[:400] if isinstance(exc,RuntimeError) else type(exc).__name__
        finally:
            if locked:
                connection.execute(text("SELECT RELEASE_LOCK('pc_insight_ai:batch')"))
    return batch_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy batch nhập giá linh kiện")
    parser.add_argument("--source", choices=["all", *SOURCES], default="all")
    parser.add_argument("--mode", choices=["archive", "demo", "live"], default=MODE)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    batch_id = run_batch(args.source, args.mode)
    with SessionLocal() as session:
        run = session.get(PipelineRun, batch_id)
        print(f"{batch_id} | {run.status} | {run.valid} hợp lệ | {run.snapshots} snapshot | {run.error or ''}")
        raise SystemExit(int(run.status == "failed"))


if __name__ == "__main__":
    main()
