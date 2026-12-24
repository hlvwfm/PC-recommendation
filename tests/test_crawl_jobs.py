from contextlib import nullcontext
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.models import Offer, PipelineRun, PipelineStep, PriceHistory, Retailer, TrainingRun
from pipeline import extract, refresh_all, worker


@pytest.fixture
def sessions(monkeypatch):
    engine=create_engine("sqlite://")
    for model in (Offer,PipelineRun,PipelineStep,PriceHistory,Retailer,TrainingRun):
        model.__table__.create(engine)
    maker=sessionmaker(engine,expire_on_commit=False)
    monkeypatch.setattr(refresh_all,"SessionLocal",maker)
    monkeypatch.setattr(worker,"SessionLocal",maker)
    return maker


class Lock:
    """Giả lập khóa batch của MySQL."""
    def __init__(self,free): self.free,self.released=free,False
    def scalar(self,_): return int(self.free)
    def execute(self,_): self.released=True


def test_full_refresh_reads_only_enabled_shops(sessions):
    with sessions.begin() as db:
        db.add_all([Retailer(code="hacom",label="HACOM",website="",enabled=True),
                    Retailer(code="phongvu",label="Phong Vũ",website="",enabled=False)])
    assert refresh_all.enabled_sources(["phongvu","hacom"])==["hacom"]


def test_each_refresh_has_its_own_progress_file():
    first,second=(refresh_all.progress_file(datetime(2026,12,day)) for day in (21,24))
    assert first!=second


@pytest.mark.parametrize("free,status",[(True,"failed"),(False,"running")])
def test_restart_fails_a_stopped_batch_but_not_a_live_one(sessions,free,status):
    with sessions.begin() as db:
        db.add_all([PipelineRun(id="a",source="all",mode="live",status="running"),
                    PipelineRun(id="b",source="all",mode="live",status="pending"),
                    TrainingRun(id="c",status="running",updated_at=datetime.now())])
    lock=Lock(free)
    worker.fail_unfinished(lock)
    with sessions() as db:
        assert db.get(PipelineRun,"a").status==status
        assert db.get(PipelineRun,"b").status=="pending" and db.get(TrainingRun,"c").status=="running"
    assert lock.released==free


PAGE='<script type="application/ld+json">{"@type":"Product","name":"SSD A","offers":{"@type":"Offer","price":"1000000","priceCurrency":"VND"}}</script>'


def crawl(monkeypatch,pages):
    """Cửa hàng giả: nội dung trang, mã HTTP hoặc lỗi mạng theo đường dẫn. Trả đường dẫn bị xóa giá, lỗi và các trang đã mở."""
    shop,seen="https://hacom.vn",[]
    def page(_,url):
        path=url.removeprefix(shop)
        seen.append(path)
        if path=="/robots.txt":
            return SimpleNamespace(headers={"Content-Type":"text/plain"},text="User-agent: *\nDisallow: /cam/")
        found=pages.get(path,301)
        if isinstance(found,Exception):
            raise found
        if isinstance(found,int):
            raise httpx.HTTPStatusError("",request=None,response=httpx.Response(found,headers={"location":"/khac"}))
        return SimpleNamespace(text=found,url=url)
    monkeypatch.setattr(extract,"request_page",page)
    monkeypatch.setattr(extract.time,"sleep",lambda _:None)
    details=extract.extract_live("hacom",[(shop+path,"ssd") for path in pages])[1]
    return [url.removeprefix(shop) for url in details["gone"]],details["failures"],seen


def test_removed_pages_lose_their_price_but_unclear_pages_keep_it(monkeypatch):
    gone,failures,seen=crawl(monkeypatch,{"/a":PAGE,"/404":404,"/trong":"<html></html>","/chuyen":301,"/usd":PAGE.replace("VND","USD"),
                                          "/302":302,"/500":500,"/mang":httpx.ConnectError(""),"/cam/x":PAGE})
    assert sorted(gone)==["/404","/chuyen","/trong"] and "/cam/x" not in seen
    assert failures=={"missing_product":1,"http_301":1,"missing_vnd_price":1,"http_302":1,"http_500":1,"network_error":1,"robots_disallowed":1}


def test_nothing_is_cleared_when_no_page_could_be_read(monkeypatch):
    assert crawl(monkeypatch,{"/trong":"<html></html>","/chuyen":301})[0]==[]


def test_cleared_price_keeps_its_history(sessions,monkeypatch):
    monkeypatch.setattr(refresh_all,"engine",SimpleNamespace(connect=lambda:nullcontext(Lock(True))))
    monkeypatch.setattr(refresh_all,"store_rows",lambda *_:None)
    with sessions.begin() as db:
        db.add_all([Offer(id=i,component_id=i,retailer="hacom",url=f"https://hacom.vn/{i}",url_key=str(i),price=100,stock="in") for i in (1,2)])
        db.add(PriceHistory(component_id=1,offer_id=1,batch_id="a",price=100,observed_at=datetime(2026,12,21),is_synthetic=False))
    refresh_all.save("hacom",[],{"gone":["https://hacom.vn/1"],"extracted":1,"selected":2},datetime.now())
    with sessions() as db:
        assert [(x.price,x.stock) for x in db.query(Offer).order_by(Offer.id)]==[(None,"out"),(100,"in")]
        assert db.query(PriceHistory).one().price==100
