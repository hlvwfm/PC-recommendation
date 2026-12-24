"""Tính năng bổ sung cho danh mục, tài khoản và suy luận mô hình."""
import hashlib
import json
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
from .models import Benchmark, Component, ComponentSpec, ModelVersion, Preference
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


def typical_error(config:dict,category:str) -> float|None:
    """Sai số trung vị (%), trung bình 20 lần chia nếu đánh giá đó dùng đúng bảng dữ liệu của mô hình, nếu không thì của một lần kiểm thử."""
    try:
        report=json.loads((ROOT/"reports"/"evaluation"/"repeated_splits.json").read_text(encoding="utf-8"))
        if report["dataset_version"]==config["dataset_version"]:
            return report["categories"][category]["methods"][config["name"]]["mdape"]["mean"]
    except (OSError,KeyError,ValueError):
        pass
    return config["metrics"][config["name"]]["test"].get("mdape")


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
    from ml.train import FEATURES, model_inputs
    if not any(field in spec for field in fields if field in FEATURES[component.category]):
        return fallback
    import pandas as pd
    inputs=model_inputs(component.category,component.name,component.brand,spec)
    try:
        estimator=load_artifact(artifact,config["checksum"])
        value=max(1,round(estimator.predict(pd.DataFrame([inputs],columns=fields))[0]))
    except (OSError,ValueError,TypeError,ImportError):
        return fallback
    return {"status":"available","estimated_price":value,"model":config["name"],"version":model.version,
            "test_mdape":typical_error(config,component.category),"data_mode":"live"}
