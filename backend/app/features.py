"""Tính năng bổ sung cho danh mục, tài khoản và suy luận mô hình."""
import hashlib
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from pipeline.normalization import CATEGORIES
from recommendation.service import USES
from .auth import Current, Db
from .database import ROOT
from .models import Benchmark, Component, ComponentSpec, Favorite, ModelVersion, Preference
from .source_rights import reference_only

router=APIRouter(tags=["Danh mục và tài khoản"])


class PreferenceInput(BaseModel):
    use_case:str=Field(default="",max_length=60)
    budget:int|None=Field(default=None,ge=0,le=2_000_000_000)
    preferred_brand:str=Field(default="",max_length=80)


@router.get("/users/me/preferences")
def preferences(user:Current,db:Db) -> dict:
    row=db.get(Preference,user.id)
    return row.values if row else PreferenceInput().model_dump()


@router.put("/users/me/preferences")
def save_preferences(body:PreferenceInput,user:Current,db:Db) -> dict:
    if body.use_case and body.use_case not in USES:
        raise HTTPException(422,"Nhu cầu sử dụng không hợp lệ.")
    values=body.model_dump()
    db.merge(Preference(user_id=user.id,values=values))
    db.commit()
    return values


@router.get("/favorites")
def favorites(user:Current,db:Db) -> list:
    return [{"id":c.id,"name":c.name,"category":c.category} for c in db.scalars(select(Component)
        .join(Favorite,Favorite.component_id==Component.id).where(Favorite.user_id==user.id,Component.active.is_(True)))]


@router.put("/favorites/{component_id}",status_code=204)
def add_favorite(component_id:int,user:Current,db:Db) -> None:
    component=db.get(Component,component_id)
    if not component or not component.active:
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    db.merge(Favorite(component_id=component_id,user_id=user.id))
    db.commit()


@router.delete("/favorites/{component_id}",status_code=204)
def remove_favorite(component_id:int,user:Current,db:Db) -> None:
    row=db.get(Favorite,(user.id,component_id))
    if row:
        db.delete(row)
        db.commit()


@router.get("/benchmarks/{component_id}")
def benchmarks(component_id:int,db:Db) -> list:
    if not db.get(Component,component_id):
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    return [{"name":r.label,"score":r.score,"source":r.source,"source_url":r.source_url} for r in db.scalars(
        select(Benchmark).where(Benchmark.component_id==component_id).order_by(Benchmark.label))]


@lru_cache(maxsize=16)
def load_artifact(path:Path,expected:str):
    import joblib
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise ValueError("Checksum không khớp.")
    return joblib.load(path)


@router.get("/components/{component_id}/estimate")
def estimate(component_id:int,db:Db) -> dict:
    component=db.get(Component,component_id)
    if not component or not component.active:
        raise HTTPException(404,"Không tìm thấy linh kiện.")
    fallback={"status":"insufficient","message":"Chưa có mô hình đạt ngưỡng hoặc thiếu thông số để ước lượng."}
    if reference_only(db,component_id):
        return fallback
    model=db.scalar(select(ModelVersion).where(ModelVersion.task==f"price_estimation:{component.category}",
                                             ModelVersion.active.is_(True),ModelVersion.data_mode=="live"))
    if not model:
        return fallback
    config=model.metadata_json
    if not config.get("source_exclusions"):
        return fallback
    root=(ROOT/"ml"/"artifacts").resolve()
    artifact=(ROOT/config["artifact"]).resolve()
    if not artifact.is_relative_to(root) or artifact.suffix!=".joblib" or not artifact.is_file() or not re.fullmatch(r"[a-f0-9]{64}",config["checksum"]):
        return fallback
    specs=db.get(ComponentSpec,component.id)
    spec=specs.values if specs else {}
    fields=config["feature_schema"]
    if not any(field in spec for field in fields if field!="brand"):
        return fallback
    import pandas as pd
    import numpy as np
    inputs={field:spec.get(field,np.nan) for field in fields}
    inputs["brand"]=component.brand or "unknown"
    try:
        estimator=load_artifact(artifact,config["checksum"])
        value=max(1,round(estimator.predict(pd.DataFrame([inputs],columns=fields))[0]))
    except (OSError,ValueError,TypeError,ImportError):
        return fallback
    return {"status":"available","estimated_price":value,"model":config["name"],"version":model.version,
            "test_mae":config["metrics"][config["name"]]["test"]["mae"],"data_mode":"live"}
