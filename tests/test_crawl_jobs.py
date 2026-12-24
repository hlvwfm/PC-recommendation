from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.models import PipelineRun, Retailer, TrainingRun
from pipeline import refresh_all, worker


@pytest.fixture
def sessions(monkeypatch):
    engine=create_engine("sqlite://")
    for model in (PipelineRun,Retailer,TrainingRun):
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
