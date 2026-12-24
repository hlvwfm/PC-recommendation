"""Kiểm tra trên SQLite trong bộ nhớ, không cần MySQL hay ứng dụng đang chạy."""
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import Alert, Component, ComponentSpec, Offer
from pipeline.run_batch import link_products


@pytest.fixture
def sessions():
    engine=create_engine("sqlite://")
    @event.listens_for(engine,"before_cursor_execute",retval=True)
    def mysql_ignore(_conn,_cursor,sql,params,_context,_many):
        return sql.replace("UPDATE IGNORE","UPDATE OR IGNORE"),params
    Base.metadata.create_all(engine)
    return sessionmaker(engine,expire_on_commit=False)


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
