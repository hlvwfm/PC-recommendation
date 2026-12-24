"""Cập nhật giá toàn bộ danh mục của các cửa hàng đang bật. Chạy lại trong ngày để tiếp tục phần còn dở.
Sang ngày khác, thêm --before với ngày bắt đầu để tiếp tục lượt cũ.

python -m pipeline.refresh_all [--before 2026-12-21] [--sources hacom phongvu] [--limit 100]
"""
import argparse
import json
import threading
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from sqlalchemy import or_, select, text, update

from backend.app.database import ROOT, SessionLocal, engine
from backend.app.models import Component, Offer, PipelineRun, PipelineStep, Retailer
from .extract import extract_live
from .normalization import SOURCES
from .run_batch import now, store_rows

CHUNK = 100
writing = threading.Lock()


def progress_file(before: datetime) -> Path:
    """Mỗi lượt cập nhật có tệp tiến độ riêng, để lượt sau không bỏ qua các trang đã đọc ở lượt trước."""
    return ROOT / "logs" / f"refresh_attempted_{before:%Y-%m-%d}.txt"


def enabled_sources(sources: list[str]) -> list[str]:
    with SessionLocal() as db:
        enabled = set(db.scalars(select(Retailer.code).where(Retailer.enabled.is_(True))))
    return [code for code in sources if code in enabled]


def pending(source: str, before: datetime, attempted: set[str]) -> list[tuple[str, str]]:
    query = select(Offer.url,Component.category).join(Component,Component.id==Offer.component_id).where(
        Offer.retailer==source,Component.active.is_(True),or_(Offer.observed_at.is_(None),Offer.observed_at<before)
    ).order_by(Offer.price.is_(None),Offer.id)
    with SessionLocal() as db:
        return [(url,category) for url,category in db.execute(query) if url not in attempted]


def save(source: str, rows: list, details: dict, started: datetime) -> PipelineRun:
    """Ghi một phần vào MySQL, dùng chung khóa với batch thường."""
    with writing, engine.connect() as lock:
        if not lock.scalar(text("SELECT GET_LOCK('pc_insight_ai:batch', 300)")):
            raise RuntimeError("Batch khác đang chạy quá lâu.")
        try:
            with SessionLocal.begin() as db:
                run = PipelineRun(id=uuid.uuid4().hex,source=source,mode="live",status="running",started_at=started,
                                  records=0,valid=0,invalid=0,inserted=0,updated=0,snapshots=0)
                db.add(run)
                db.flush()
                # Trang đã gỡ: giữ lịch sử giá, bỏ giá hiện tại.
                if details["gone"]:
                    db.execute(update(Offer).where(Offer.retailer==source,Offer.url.in_(details["gone"])).values(
                        price=None,list_price=None,stock="out",observed_at=now()))
                store_rows(db,run,{source:rows})
                run.status = "success" if details["extracted"]+len(details["gone"])==details["selected"] else "partial"
                run.ended_at = now()
                db.add(PipelineStep(batch_id=run.id,step="extract",status=run.status,duration_ms=0,
                                    metadata_json={"sources":[source],"live_results":{source:details}}))
            return run
        finally:
            lock.execute(text("SELECT RELEASE_LOCK('pc_insight_ai:batch')"))


def refresh(source: str, before: datetime, attempted: set[str], limit: int | None) -> str:
    urls = pending(source,before,attempted)[:limit]
    totals = Counter()
    print(f"{source}: {len(urls)} trang",flush=True)
    for start in range(0,len(urls),CHUNK):
        part,started = urls[start:start+CHUNK],now()
        rows,details = extract_live(source,part)
        save(source,rows,details,started)
        blocked = [key for key in ("http_401","http_403","http_429") if key in details["failures"]]
        done = [url for url,_ in part[:details["attempted"]]] if blocked else [url for url,_ in part]
        with writing, progress_file(before).open("a",encoding="utf-8") as output:
            output.writelines(url+"\n" for url in done)
        totals.update(read=details["extracted"],gone=len(details["gone"]),failed=sum(details["failures"].values()))
        print(f"{now():%H:%M} {source} {start+len(part)}/{len(urls)} {dict(totals)} {json.dumps(details['failures'])}",flush=True)
        if blocked:
            return f"{source}: dừng vì máy chủ từ chối ({blocked[0]})"
    return f"{source}: xong {dict(totals)}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Cập nhật giá toàn bộ danh mục")
    parser.add_argument("--before",type=datetime.fromisoformat,default=now().replace(hour=0,minute=0,second=0),
                        help="Cập nhật các giá quan sát trước ngày này, mặc định là hôm nay")
    parser.add_argument("--sources",nargs="*",choices=list(SOURCES),default=list(SOURCES))
    parser.add_argument("--limit",type=int,default=None,help="Số trang tối đa mỗi cửa hàng")
    args = parser.parse_args()
    sources = enabled_sources(args.sources)
    if skipped := [code for code in args.sources if code not in sources]:
        print(f"Bỏ qua cửa hàng đang tắt: {', '.join(skipped)}. Bật trong trang quản trị nếu cần.",flush=True)
    if not sources:
        return
    progress = progress_file(args.before)
    progress.parent.mkdir(exist_ok=True)
    attempted = set(progress.read_text(encoding="utf-8").split()) if progress.exists() else set()
    with ThreadPoolExecutor(len(sources)) as pool:
        jobs = {code:pool.submit(refresh,code,args.before,attempted,args.limit) for code in sources}
        for code,job in jobs.items():
            try:
                print(job.result(),flush=True)
            except Exception as exc:
                print(f"{code}: lỗi {type(exc).__name__} {exc}"[:300],flush=True)


if __name__ == "__main__":
    main()
