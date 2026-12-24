"""API quản trị và hàng chờ tách khỏi luồng yêu cầu HTTP."""
import csv
import io
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete,func,select,update

from pipeline.normalization import CATEGORIES,SOURCES
from .auth import Admin, Db, public
from .database import MODE, ROOT
from .models import (Alert, AuditLog, Build, BuildItem, ChatMessage, Component, ComponentSpec, DailyPrice, MatchCandidate, ModelVersion,
                     Offer, PipelineRun, PipelineStep, PriceHistory, QualityLog, RawRecord, Retailer, Setting, TrainingRun, User, Watch)
from .catalog import summary

router=APIRouter(prefix="/admin",tags=["Quản trị"])


def log(db:Db,admin:Admin,action:str,**details):
    db.add(AuditLog(user_id=admin.id,action=action,details=details))


def dump_run(row:PipelineRun) -> dict:
    return {c.name:getattr(row,c.name) for c in PipelineRun.__table__.columns}


@router.get("/overview")
def overview(admin:Admin,db:Db) -> dict:
    counts={name:db.scalar(select(func.count()).select_from(model)) for name,model in
            [("users",User),("builds",Build),("alerts",Alert),("ai_calls",ChatMessage)]}
    statuses=dict(db.execute(select(PipelineRun.status,func.count()).group_by(PipelineRun.status)).all())
    return {**summary(db),**counts,"pipeline_statuses":statuses}


@router.get("/pipelines")
def pipelines(admin:Admin,db:Db) -> list:
    return [dump_run(r) for r in db.scalars(select(PipelineRun).order_by(PipelineRun.created_at.desc(),PipelineRun.id.desc()).limit(80))]


class NewBatch(BaseModel):
    source:str=Field(default="all",max_length=30)


@router.post("/pipelines",status_code=202)
def new_pipeline(body:NewBatch,admin:Admin,db:Db) -> dict:
    if body.source not in {"all",*SOURCES}:
        raise HTTPException(422,"Nguồn thu thập không hợp lệ.")
    if MODE=="live":
        enabled=select(Retailer.code).where(Retailer.enabled.is_(True))
        if body.source!="all":
            enabled=enabled.where(Retailer.code==body.source)
        if not db.scalar(enabled.limit(1)):
            raise HTTPException(422,"Chưa có nguồn live đang bật cho batch này.")
        if db.scalar(select(PipelineRun.id).where(PipelineRun.mode=="live",PipelineRun.status.in_(("pending","running"))).limit(1)):
            raise HTTPException(409,"Đang có batch live trong hàng chờ hoặc đang chạy.")
    run=PipelineRun(id=uuid.uuid4().hex,source=body.source,mode=MODE,status="pending")
    db.add(run)
    log(db,admin,"queue_pipeline",run_id=run.id)
    db.commit()
    return dump_run(run)


@router.get("/pipelines/{batch_id}")
def pipeline(batch_id:str,admin:Admin,db:Db) -> dict:
    run=db.get(PipelineRun,batch_id)
    if not run:
        raise HTTPException(404,"Không tìm thấy batch.")
    return {**dump_run(run),"quality":[dict(issue=r.issue,count=r.count,source=r.source) for r in db.scalars(
        select(QualityLog).where(QualityLog.batch_id==batch_id))],"snapshots_files":[r.relative_path for r in db.scalars(
        select(RawRecord).where(RawRecord.batch_id==batch_id))],
        "steps":[dict(step=r.step,status=r.status,duration_ms=r.duration_ms,details=r.metadata_json) for r in db.scalars(
            select(PipelineStep).where(PipelineStep.batch_id==batch_id))]}


@router.post("/pipelines/{batch_id}/retry",status_code=202)
def retry(batch_id:str,admin:Admin,db:Db) -> dict:
    run=db.get(PipelineRun,batch_id,with_for_update=True)
    if not run or run.status not in {"partial","failed"}:
        raise HTTPException(409,"Chỉ chạy lại batch lỗi hoặc thành công một phần.")
    for row in db.scalars(select(QualityLog).where(QualityLog.batch_id==batch_id)):
        db.delete(row)
    for key in ("records","valid","invalid","inserted","updated","snapshots"):
        setattr(run,key,0)
    run.status,run.error,run.ended_at="pending",None,None
    run.retries+=1
    log(db,admin,"retry_pipeline",run_id=run.id)
    db.commit()
    return dump_run(run)


@router.get("/models")
def models(admin:Admin,db:Db) -> dict:
    return {"versions":[{"id":m.id,"task":m.task,"version":m.version,"data_mode":m.data_mode,"active":m.active,
                         "metadata":m.metadata_json,"created_at":m.created_at} for m in db.scalars(select(ModelVersion).order_by(ModelVersion.id.desc()).limit(60))],
            "training":[dict(id=r.id,status=r.status,message=r.message,started_at=r.created_at) for r in db.scalars(
                select(TrainingRun).order_by(TrainingRun.created_at.desc()).limit(30))]}


@router.post("/models/train",status_code=202)
def train(admin:Admin,db:Db) -> dict:
    run=TrainingRun(id=uuid.uuid4().hex,status="pending")
    db.add(run)
    log(db,admin,"queue_training",run_id=run.id)
    db.commit()
    return {"id":run.id,"status":run.status}


@router.post("/models/{model_id}/activate")
def activate(model_id:int,admin:Admin,db:Db) -> dict:
    selected=db.get(ModelVersion,model_id)
    if not selected:
        raise HTTPException(404,"Không tìm thấy phiên bản mô hình.")
    if not selected.metadata_json.get("quality_pass",selected.task.startswith("price_forecasting:")):
        raise HTTPException(409,"Phiên bản chưa đạt ngưỡng đánh giá.")
    if selected.task.startswith(("price_estimation:","clustering:","forecast_benchmark:")) and not selected.metadata_json.get("source_exclusions"):
        raise HTTPException(409,"Phiên bản trước chưa áp dụng giới hạn nguồn hiện tại.")
    for candidate in db.scalars(select(ModelVersion).where(ModelVersion.task==selected.task).with_for_update()):
        candidate.active=candidate.id==selected.id
    log(db,admin,"activate_model",model_id=model_id)
    db.commit()
    return {"id":selected.id,"active":True}


@router.get("/models/{model_id}/figure")
def model_figure(model_id:int,admin:Admin,db:Db) -> FileResponse:
    row=db.get(ModelVersion,model_id)
    root=(ROOT/"reports"/"figures").resolve()
    value=row.metadata_json.get("figure") if row else None
    if value:
        file=(ROOT/value).resolve()
        if file.is_relative_to(root) and file.is_file() and file.suffix==".png":
            return FileResponse(file,media_type="image/png")
    raise HTTPException(404,"Chưa có biểu đồ cho mô hình này.")


@router.get("/users")
def users(admin:Admin,db:Db) -> list:
    return [public(user) for user in db.scalars(select(User).order_by(User.id.desc()).limit(200))]


class UserState(BaseModel):
    enabled:bool


class UserRole(BaseModel):
    role:str


@router.patch("/users/{user_id}")
def user_state(user_id:int,body:UserState,admin:Admin,db:Db) -> dict:
    user=db.get(User,user_id)
    if not user:
        raise HTTPException(404,"Không tìm thấy người dùng.")
    if user.id==admin.id:
        raise HTTPException(409,"Không thể khóa tài khoản quản trị hiện tại.")
    user.enabled=body.enabled
    log(db,admin,"update_user",user_id_updated=user_id,enabled=user.enabled)
    db.commit()
    return public(user)


@router.patch("/users/{user_id}/role")
def change_role(user_id:int,body:UserRole,admin:Admin,db:Db) -> dict:
    user=db.get(User,user_id)
    if not user:
        raise HTTPException(404,"Không tìm thấy người dùng.")
    if user.id==admin.id or body.role not in {"admin","user"}:
        raise HTTPException(422,"Vai trò không hợp lệ cho thao tác này.")
    user.role=body.role
    log(db,admin,"update_role",user_id_updated=user_id,role=body.role)
    db.commit()
    return public(user)


@router.get("/settings")
def settings(admin:Admin,db:Db) -> dict:
    from os import getenv
    from ai_assistant.service import configured
    clock=db.get(Setting,"pipeline")
    return {"mode":MODE,"hour_interval":clock.value["hour_interval"] if clock else float(getenv("PIPELINE_INTERVAL_HOURS","6")),
            "ai_configured":configured(),
            "retailers":[dict(code=r.code,label=r.label,enabled=r.enabled) for r in db.scalars(select(Retailer).order_by(Retailer.label))]}


class Schedule(BaseModel):
    hour_interval:float=Field(ge=0.25,le=168)


@router.put("/settings/pipeline")
def schedule(body:Schedule,admin:Admin,db:Db) -> dict:
    db.merge(Setting(key="pipeline",value=body.model_dump()))
    log(db,admin,"update_pipeline_schedule",hour_interval=body.hour_interval)
    db.commit()
    return body.model_dump()


@router.patch("/settings/retailers/{code}")
def retailer_enabled(code:str,body:UserState,admin:Admin,db:Db) -> dict:
    retailer=db.get(Retailer,code)
    if not retailer:
        raise HTTPException(404,"Không tìm thấy nhà bán lẻ.")
    retailer.enabled=body.enabled
    log(db,admin,"update_source_status",source=code,enabled=body.enabled)
    db.commit()
    return {"code":code,"enabled":body.enabled}


@router.get("/audit")
def audit(admin:Admin,db:Db) -> list:
    return [dict(id=r.id,action=r.action,details=r.details,created_at=r.created_at,user_id=r.user_id) for r in db.scalars(
        select(AuditLog).order_by(AuditLog.id.desc()).limit(100))]


class CatalogEdit(BaseModel):
    name:str=Field(min_length=3,max_length=500)
    brand:str|None=Field(default=None,max_length=80)
    active:bool=True


class ImportInput(BaseModel):
    csv_text:str=Field(min_length=20,max_length=4_000_000)


@router.post("/components/import",status_code=202)
def import_csv(body:ImportInput,admin:Admin,db:Db) -> dict:
    content=body.csv_text.lstrip("\ufeff")
    try:
        reader=csv.DictReader(io.StringIO(content))
        if not {"product_name","url","category"} <= set(reader.fieldnames or []):
            raise HTTPException(422,"CSV cần các cột product_name, url và category.")
        count=0
        for line in reader:
            count+=1
            if count>10000 or None in line:
                raise HTTPException(422,"CSV không đúng cấu trúc hoặc vượt 10.000 dòng.")
        if not count:
            raise HTTPException(422,"CSV chưa có dữ liệu.")
    except csv.Error as exc:
        raise HTTPException(422,"CSV không đọc được.") from exc
    job=PipelineRun(id=uuid.uuid4().hex,source="manual",mode="manual",status="pending")
    folder=ROOT/"data"/"manual"
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/f"{job.id}.csv"
    with path.open("x",encoding="utf-8",newline="") as batch:
        batch.write(content)
    db.add(job)
    log(db,admin,"import_catalog_csv",run_id=job.id,rows=count)
    db.commit()
    return dump_run(job)


@router.get("/components/export")
def export_csv(admin:Admin,db:Db,category:str|None=None) -> Response:
    query=select(Component,Offer).join(Offer,Offer.component_id==Component.id).where(Component.active.is_(True)).order_by(Offer.id)
    if category:
        if category not in CATEGORIES:
            raise HTTPException(422,"Danh mục không hợp lệ.")
        query=query.where(Component.category==category)
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["product_name","url","category","brand","current_price","stock_status","updated_at"])
    for product,offer in db.execute(query.limit(10000)):
        cells=[product.name,offer.url,product.category,product.brand,offer.price,offer.stock,offer.observed_at]
        writer.writerow(["'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r","\n")) else v for v in cells])
    return Response("\ufeff"+output.getvalue(),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=pc-insight.csv"})


@router.patch("/components/{component_id}")
def edit(component_id:int,body:CatalogEdit,admin:Admin,db:Db) -> dict:
    component=db.get(Component,component_id)
    if not component:
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    component.name,component.brand,component.active=body.name,body.brand,body.active
    log(db,admin,"edit_component",component_id=component_id)
    db.commit()
    return {"id":component.id,**body.model_dump()}


@router.get("/matching")
def matching(admin:Admin,db:Db) -> list:
    records=db.scalars(select(MatchCandidate).where(MatchCandidate.status=="pending").order_by(MatchCandidate.score.desc()).limit(40))
    items=[]
    for row in records:
        offer=db.get(Offer,row.offer_id)
        original=db.get(Component,offer.component_id)
        candidate=db.get(Component,row.candidate_id)
        if original.active and candidate.active and original.id!=candidate.id:
            items.append(dict(id=row.id,score=row.score,source=offer.retailer,original=original.name,target=candidate.name,
                              from_id=original.id,to_id=candidate.id))
    return items


class MatchDecision(BaseModel):
    approved:bool


@router.patch("/matching/{match_id}")
def matching_decision(match_id:int,body:MatchDecision,admin:Admin,db:Db) -> dict:
    from pipeline.matching import identity_conflicts
    from pipeline.run_batch import aggregate
    row=db.get(MatchCandidate,match_id,with_for_update=True)
    if not row or row.status!="pending":
        raise HTTPException(404,"Ánh xạ không còn chờ xác nhận.")
    if body.approved:
        offer=db.get(Offer,row.offer_id,with_for_update=True)
        before=db.get(Component,offer.component_id)
        after=db.get(Component,row.candidate_id)
        left,right=[db.get(ComponentSpec,c.id) for c in (before,after)]
        if before.id==after.id or before.category!=after.category or not after.active or (
            left and right and identity_conflicts(left.values,right.values)
        ):
            raise HTTPException(409,"Thông số còn mâu thuẫn hoặc ánh xạ đã thay đổi.")
        offer.component_id=after.id
        db.execute(update(PriceHistory).where(PriceHistory.offer_id==offer.id).values(component_id=after.id))
        db.flush()
        db.execute(delete(DailyPrice).where(DailyPrice.component_id.in_([before.id,after.id])))
        for synthetic in (False,True):
            aggregate(db,synthetic)
        if not db.scalar(select(func.count()).select_from(Offer).where(Offer.component_id==before.id)):
            before.active=False
            for model in (Alert,Watch,BuildItem):
                db.execute(update(model).where(model.component_id==before.id).values(component_id=after.id).prefix_with("IGNORE"),
                           execution_options={"synchronize_session":False})
    row.status="approved" if body.approved else "rejected"
    log(db,admin,"review_match",candidate_id=match_id,approved=body.approved)
    db.commit()
    return {"id":row.id,"status":row.status}
