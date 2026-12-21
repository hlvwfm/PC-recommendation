"""Hàm dùng chung cho notebook với các mẫu dữ liệu và phiên bản có thật."""
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from backend.app.catalog import summary
from backend.app.database import ROOT, SessionLocal
from backend.app.models import ModelVersion
from ml.train import dataset

FIGURES=ROOT/"reports"/"figures"/"notebooks"
FIGURES.mkdir(parents=True,exist_ok=True)


def market():
    with SessionLocal() as db:
        return summary(db)


def data():
    with SessionLocal() as db:
        return dataset(db)


def models(prefix:str):
    with SessionLocal() as db:
        versions=db.scalars(select(ModelVersion).where(ModelVersion.task.startswith(prefix)).order_by(ModelVersion.id.desc()))
        output={}
        for row in versions:
            output.setdefault(row.task,row.metadata_json)
        return output
