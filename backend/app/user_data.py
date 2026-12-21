"""Quản lý cấu hình, danh sách theo dõi, cảnh báo và thông báo theo chủ sở hữu."""
import secrets

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from recommendation.service import BuildRequest, Choice, pricing
from .auth import Current, Db
from .models import Alert, Build, BuildItem, Component, Notification, Retailer, Watch

router = APIRouter(tags=["Dữ liệu cá nhân"])


def component_or_404(db: Db, component_id: int) -> Component:
    item = db.get(Component,component_id)
    if not item or not item.active:
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    return item


class NewBuild(BuildRequest):
    name: str = Field(min_length=2,max_length=120)


class AlertInput(BaseModel):
    component_id: int = Field(gt=0)
    retailer: str | None = Field(default=None,max_length=30)
    target: int = Field(gt=0,le=10**10)


class Enabled(BaseModel):
    active: bool


def get_build(build: Build,db: Db) -> dict:
    rows = list(db.scalars(select(BuildItem).where(BuildItem.build_id==build.id).order_by(BuildItem.component_id)))
    return {"id":build.id,"name":build.name,"budget":build.budget,"share_code":build.share_code,
            "created_at":build.created_at, "items":[Choice(component_id=r.component_id,quantity=r.quantity,offer_id=r.offer_id,owned=r.owned) for r in rows]}


@router.get("/builds")
def builds(user: Current,db: Db) -> list:
    return [get_build(build,db) for build in db.scalars(select(Build).where(Build.user_id==user.id).order_by(Build.id.desc()).limit(100))]


@router.post("/builds",status_code=201)
def create_build(body: NewBuild,user: Current,db: Db) -> dict:
    pricing(db,body)
    if not body.items:
        raise HTTPException(422,"Thêm ít nhất một linh kiện.")
    build = Build(user_id=user.id,name=body.name.strip(),budget=body.budget)
    db.add(build)
    db.flush()
    db.add_all(BuildItem(build_id=build.id,**item.model_dump()) for item in body.items)
    db.commit()
    return get_build(build,db)


def owned_build(build_id:int,user:Current,db:Db) -> Build:
    build=db.get(Build,build_id)
    if not build or build.user_id!=user.id:
        raise HTTPException(404,"Không tìm thấy cấu hình.")
    return build


@router.post("/builds/{build_id}/share")
def share(build_id:int,user:Current,db:Db) -> dict:
    build=owned_build(build_id,user,db)
    if not build.share_code:
        build.share_code=secrets.token_urlsafe(24)
        db.commit()
    return {"share_code":build.share_code}


@router.get("/builds/shared/{code}")
def shared(code:str,db:Db) -> dict:
    build=db.scalar(select(Build).where(Build.share_code==code))
    if not build:
        raise HTTPException(404,"Liên kết cấu hình không còn hiệu lực.")
    return get_build(build,db)


@router.delete("/builds/{build_id}",status_code=204)
def delete_build(build_id:int,user:Current,db:Db) -> None:
    db.delete(owned_build(build_id,user,db))
    db.commit()


@router.get("/watchlists")
def watching(user:Current,db:Db) -> list:
    return [{"id":c.id,"name":c.name,"category":c.category} for c in db.scalars(select(Component).join(
        Watch,Watch.component_id==Component.id).where(Watch.user_id==user.id))]


@router.put("/watchlists/{component_id}",status_code=204)
def watch(component_id:int,user:Current,db:Db) -> None:
    component_or_404(db,component_id)
    db.merge(Watch(user_id=user.id,component_id=component_id))
    db.commit()


@router.delete("/watchlists/{component_id}",status_code=204)
def unwatch(component_id:int,user:Current,db:Db) -> None:
    row=db.get(Watch,(user.id,component_id))
    if row:
        db.delete(row)
        db.commit()


def alert_data(alert:Alert,name:str) -> dict:
    return {"id":alert.id,"component_id":alert.component_id,"name":name,"retailer":alert.retailer,
            "target":alert.target,"active":alert.active,"triggered":alert.triggered}


@router.get("/alerts")
def alerts(user:Current,db:Db) -> list:
    return [alert_data(a,name) for a,name in db.execute(select(Alert,Component.name).join(
        Component,Component.id==Alert.component_id).where(Alert.user_id==user.id).order_by(Alert.id.desc()))]


@router.post("/alerts",status_code=201)
def create_alert(body:AlertInput,user:Current,db:Db) -> dict:
    component = component_or_404(db,body.component_id)
    if body.retailer and not db.get(Retailer,body.retailer):
        raise HTTPException(422,"Nhà bán lẻ không hợp lệ.")
    row = Alert(user_id=user.id,**body.model_dump())
    db.add(row)
    db.commit()
    return alert_data(row,component.name)


def owned_alert(alert_id:int,user:Current,db:Db) -> Alert:
    row=db.get(Alert,alert_id)
    if not row or row.user_id!=user.id:
        raise HTTPException(404,"Không tìm thấy cảnh báo.")
    return row


@router.patch("/alerts/{alert_id}")
def update_alert(alert_id:int,body:Enabled,user:Current,db:Db) -> dict:
    alert=owned_alert(alert_id,user,db)
    alert.active=body.active
    db.commit()
    return alert_data(alert,db.get(Component,alert.component_id).name)


@router.delete("/alerts/{alert_id}",status_code=204)
def delete_alert(alert_id:int,user:Current,db:Db) -> None:
    db.delete(owned_alert(alert_id,user,db))
    db.commit()


@router.get("/notifications")
def notifications(user:Current,db:Db) -> list:
    return [{"id":n.id,"text":n.text,"read":n.read,"created_at":n.created_at} for n in db.scalars(select(
        Notification).where(Notification.user_id==user.id).order_by(Notification.id.desc()).limit(100))]


@router.patch("/notifications/{notification_id}",status_code=204)
def read_notification(notification_id:int,user:Current,db:Db) -> None:
    row=db.get(Notification,notification_id)
    if not row or row.user_id!=user.id:
        raise HTTPException(404,"Không tìm thấy thông báo.")
    row.read=True
    db.commit()
