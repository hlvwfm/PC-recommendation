"""Huấn luyện hồi quy giá và phân cụm trên danh mục có nguồn."""
import hashlib
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import case, func, select
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error, silhouette_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from backend.app.database import ROOT, SessionLocal
from backend.app.models import Component, ComponentSpec, ModelMetric, ModelVersion, Offer, TrainingRun
from backend.app.source_rights import REFERENCE_ONLY_RETAILERS, is_reference_url, reference_only_products
from ml.forecast import materialize
from recommendation.performance import cpu_model, cpu_multi, gpu_points, plain
from recommendation.power import gpu_chip

log=logging.getLogger(__name__)
ROOT_ARTIFACTS=ROOT/"ml"/"artifacts"
FEATURES={"cpu":["cores","tdp_w"],"gpu":["vram_gb","tdp_w","length_mm"],"ram":["capacity_gb","modules"],"ssd":["capacity_gb"]}
# Đầu vào chỉ dùng cho hồi quy: điểm hiệu năng tham chiếu của CPU, GPU và chuẩn DDR của RAM.
SCORE={"cpu":cpu_multi,"gpu":gpu_points}
TEXTS={"ram":["brand","ddr"]}
# Thông số chính của bảng trung vị, dùng làm mốc so sánh với mô hình.
LOOKUP={"cpu":["cores"],"gpu":["vram_gb"],"ram":["capacity_gb","ddr"],"ssd":["capacity_gb"]}
OTHER_CPU=re.compile(r"(threadripper|xeon|epyc|pentium|celeron|athlon)\D*?((?:e[357]?[\s-]*)?[a-z]?\d[a-z0-9]{3}(?:(?!v\d)[a-z]){0,2}(?:\s*v\d)?)")
SPEED=re.compile(r"(\d{4})\s*(?:mhz|mt)|\b(1333|1600|1866|2133|2400|2666|3000|3200|3600|4000|4800|5200|5600|6000|6400|6600|6800|7200|8000)\b")
WORKSTATION=re.compile(r"\b(?:rtx\s*)?(pro\s*r?\d{4}|a\d{3,4}|t\d{3,4}|gv100|\d{4}\s*ada)")


def model_group(category:str,name:str,model:str|None,brand:str|None,specs:dict) -> str:
    """Các sản phẩm gần như giống nhau có cùng nhóm, để không nằm ở cả tập train và tập kiểm thử."""
    title=plain(name)
    if category=="gpu":
        workstation=WORKSTATION.search(title)
        key=gpu_chip(name) or (workstation and workstation[1])
    elif category=="cpu":
        other=OTHER_CPU.search(title)
        key=cpu_model(name) or (other and other[1]+other[2])
    elif category=="ram":
        speed=SPEED.search(title)
        maker=re.sub(r"[^a-z]","",plain((brand or "").split("(")[0]))
        key="|".join(map(str,(maker,specs.get("capacity_gb"),specs.get("modules"),specs.get("ddr"),speed and (speed[1] or speed[2]))))
    else:
        key=model
    return re.sub(r"[\s-]+","",(key or re.sub(r"[^a-z0-9]","",title)).casefold())


def model_inputs(category:str,name:str,brand:str|None,specs:dict) -> dict:
    """Đầu vào của một sản phẩm. Huấn luyện và trang sản phẩm cùng dùng hàm này."""
    values={key:specs.get(key,np.nan) for key in FEATURES[category]}
    if category in SCORE:
        values["score"]=SCORE[category]({"name":name,"specs":specs})
    return {**values,"brand":brand or "unknown","ddr":specs.get("ddr") or "unknown"}


def dataset(db) -> pd.DataFrame:
    # Học giá thấp nhất của các tin chưa hết hàng. Chỉ khi không có tin nào như vậy mới dùng giá hết hàng.
    on_sale=func.min(case((Offer.stock!="out",Offer.price)))
    prices=select(Offer.component_id,func.coalesce(on_sale,func.min(Offer.price)).label("price"),on_sale.label("on_sale")).where(
        Offer.price.is_not(None)).group_by(Offer.component_id).subquery()
    query=select(Component.id,Component.category,Component.name,Component.model,Component.brand,ComponentSpec.values,ComponentSpec.provenance,prices.c.price,prices.c.on_sale).join(
        ComponentSpec,ComponentSpec.component_id==Component.id).join(prices,prices.c.component_id==Component.id).where(
            Component.active.is_(True),Component.category.in_(FEATURES),~Component.id.in_(reference_only_products())).order_by(Component.id)
    rows=[]
    for cid,category,name,model,brand,specs,provenance,price,on_sale in db.execute(query):
        if not any(key in specs for key in FEATURES[category]):
            continue
        if any(is_reference_url(url) for url in provenance.values()):
            continue
        rows.append(dict(id=cid,category=category,group=model_group(category,name,model,brand,specs),
                         price=price,on_sale=on_sale is not None,**model_inputs(category,name,brand,specs)))
    return pd.DataFrame(rows)


def table_csv(data:pd.DataFrame) -> bytes:
    return data.to_csv(index=False,lineterminator="\n").encode()


def write_metadata(artifact: Path, data: dict) -> None:
    with artifact.open("w",encoding="utf-8") as file:
        json.dump(data,file,indent=2,ensure_ascii=False,allow_nan=False)


def evaluate(y,pred) -> dict:
    return {"mae":round(float(mean_absolute_error(y,pred)),2),"rmse":round(float(root_mean_squared_error(y,pred)),2),
            "smape":round(float(np.mean(2*np.abs(y-pred)/(np.abs(y)+np.abs(pred)))*100),2),
            "mdape":round(float(np.median(np.abs(y-pred)/y)*100),2),"r2":round(float(r2_score(y,pred)),5)}


def estimators() -> dict:
    from xgboost import XGBRegressor
    from lightgbm import LGBMRegressor
    from catboost import CatBoostRegressor
    return {
        "Linear Regression":LinearRegression(),
        "Random Forest":RandomForestRegressor(n_estimators=100,max_depth=10,random_state=42,n_jobs=2),
        "XGBoost":XGBRegressor(n_estimators=90,max_depth=4,learning_rate=.06,random_state=42,n_jobs=2),
        "LightGBM":LGBMRegressor(n_estimators=90,num_leaves=16,random_state=42,n_jobs=2,verbosity=-1),
        "CatBoost":CatBoostRegressor(iterations=100,depth=4,random_seed=42,verbose=False,thread_count=2,allow_writing_files=False),
    }


def input_columns(frame:pd.DataFrame,category:str) -> tuple[list,list]:
    """Cột số có đủ dữ liệu và cột chữ."""
    numbers=[*FEATURES[category],*(["score"] if category in SCORE else [])]
    return [col for col in numbers if frame[col].notna().sum()>=10],TEXTS.get(category,["brand"])


def price_model(regressor,numbers:list,texts:list) -> TransformedTargetRegressor:
    preprocess=ColumnTransformer([
        ("numbers",Pipeline([("impute",SimpleImputer(strategy="median")),("scale",StandardScaler())]),numbers),
        ("texts",OneHotEncoder(handle_unknown="ignore",min_frequency=2,sparse_output=False),texts)
    ])
    return TransformedTargetRegressor(regressor=Pipeline([("preprocess",preprocess),("model",regressor)]),
                                      func=np.log1p,inverse_func=np.expm1)


def lookup_median(train:pd.DataFrame,rows:pd.DataFrame,category:str) -> np.ndarray:
    """Giá trung vị của các sản phẩm train cùng thông số chính, thiếu thì dùng trung vị rộng hơn."""
    prediction=np.full(len(rows),train["price"].median())
    for size in range(1,len(LOOKUP[category])+1):
        columns=LOOKUP[category][:size]
        found=rows[columns].merge(train.groupby(columns)["price"].median().rename("found").reset_index(),on=columns,how="left")["found"]
        prediction=np.where(found.notna(),found,prediction)
    return prediction


def fit_regression(frame:pd.DataFrame, category:str, version:str, destination:Path, figures:Path) -> dict:
    import matplotlib.pyplot as plt
    numbers,texts=input_columns(frame,category)
    columns=numbers+texts
    if not numbers or len(frame)<50 or frame["group"].nunique()<15:
        raise ValueError("Chưa đủ bản ghi hoặc nhóm model cho hồi quy.")
    train_idx,other_idx=next(GroupShuffleSplit(n_splits=1,test_size=.3,random_state=42).split(frame,groups=frame["group"]))
    other=frame.iloc[other_idx]
    va,te=next(GroupShuffleSplit(n_splits=1,test_size=.5,random_state=43).split(other,groups=other["group"]))
    train,validation,test=frame.iloc[train_idx],other.iloc[va],other.iloc[te]
    if min(len(validation),len(test))<5:
        raise ValueError("Tập kiểm định hoặc kiểm thử quá nhỏ.")
    results,models={},{}
    for name,regressor in estimators().items():
        model=price_model(regressor,numbers,texts)
        started=perf_counter()
        model.fit(train[columns],train["price"])
        elapsed=perf_counter()-started
        started=perf_counter()
        prediction=np.maximum(1,model.predict(validation[columns]))
        validation_time=(perf_counter()-started)/len(validation)
        results[name]={"validation":evaluate(validation["price"],prediction),"training_seconds":round(elapsed,5),
                       "inference_ms_per_row":round(validation_time*1000,5),
                       "hyperparameters":{k:v for k,v in regressor.get_params().items() if isinstance(v,(str,int,float,bool)) and not (isinstance(v,float) and not np.isfinite(v))}}
        models[name]=model
    chosen=min(results,key=lambda name:results[name]["validation"]["mae"])
    model=models[chosen]
    prediction=np.maximum(1,model.predict(test[columns]))
    results[chosen]["test"]=evaluate(test["price"],prediction)
    baseline=np.full(len(test),train["price"].median())
    naive=evaluate(test["price"],baseline)
    quality=results[chosen]["test"]["mae"]<naive["mae"]
    dest=destination/f"{category}-price.joblib"
    joblib.dump(model,dest)
    impacts=permutation_importance(model,test[columns],test["price"],n_repeats=4,random_state=42,scoring="neg_mean_absolute_error")
    feature_importance={key:round(float(value),2) for key,value in zip(columns,impacts.importances_mean)}
    fig,axes=plt.subplots(1,3,figsize=(12,3.6),layout="constrained")
    axes[0].scatter(test["price"],prediction,alpha=.6,color="#5b56bf")
    maximum=int(max(max(test["price"]),prediction.max()))
    axes[0].plot([0,maximum],[0,maximum],"--",color="#666")
    axes[0].set(xlabel="Giá quan sát (₫)",ylabel="Giá ước lượng (₫)",title="Quan sát và ước lượng")
    axes[1].hist(test["price"].to_numpy()-prediction,bins=15,color="#6d71d2")
    axes[1].set(xlabel="Sai số (₫)",title="Phân phối sai số")
    axes[2].barh(list(feature_importance),list(feature_importance.values()),color="#39958a")
    axes[2].set(xlabel="Độ thay đổi MAE (₫)",title="Tầm quan trọng đặc trưng")
    figure=figures/f"{category}-regression.png"
    fig.savefig(figure,dpi=160)
    plt.close(fig)
    return {"task":"price_estimation:"+category,"name":chosen,"version":version,"data_mode":"live","metrics":results,
            "training_date":datetime.now(timezone.utc).isoformat(),"rows":{"train":len(train),"validation":len(validation),"test":len(test)},
            "grouping":"GroupShuffleSplit theo chip GPU, model CPU, bộ thông số RAM hoặc mã SSD","feature_schema":columns,
            "preprocessor":"Điền median thông số trong tập train và one-hot thương hiệu và chuẩn DDR, huấn luyện log(1+giá)",
            "baseline_test":naive,"lookup_test":{"columns":LOOKUP[category],**evaluate(test["price"],lookup_median(train,test,category))},"feature_importance":feature_importance,
            "artifact":dest.relative_to(ROOT).as_posix(),"checksum":hashlib.sha256(dest.read_bytes()).hexdigest(),
            "figure":figure.relative_to(ROOT).as_posix(),"quality_pass":bool(quality)}


def fit_clusters(frame:pd.DataFrame,category:str,version:str,destination:Path,figures:Path) -> dict:
    import matplotlib.pyplot as plt
    columns=["price",*[col for col in FEATURES[category] if frame[col].notna().sum()>=15]]
    clean=frame[columns].copy()
    if len(clean)<40 or len(columns)<2:
        raise ValueError("Chưa đủ dữ liệu phân cụm.")
    prep=Pipeline([("impute",SimpleImputer(strategy="median")),("scale",StandardScaler())])
    x=prep.fit_transform(clean)
    results,models={},{}
    for k in range(2,7):
        km=KMeans(n_clusters=k,n_init=10,random_state=42)
        assigned=km.fit_predict(x)
        if len(set(assigned))<2:
            continue
        results[str(k)]={"silhouette":round(float(silhouette_score(x,assigned,sample_size=min(len(x),750),random_state=42)),5),
                         "inertia":round(float(km.inertia_),2)}
        models[str(k)]=km
    chosen=max(results,key=lambda k:results[k]["silhouette"])
    km=models[chosen]
    coords=PCA(n_components=2).fit_transform(x)
    sample=frame[["id","price"]].assign(cluster=km.labels_)
    profiles=[{"id":int(cluster),"count":int(len(group)),"average_price":int(group["price"].mean())}
              for cluster,group in sample.groupby("cluster")]
    dest=destination/f"{category}-clusters.joblib"
    joblib.dump(Pipeline([("preprocess",prep),("cluster",km)]),dest)
    fig,axes=plt.subplots(1,3,figsize=(12,3.6),layout="constrained")
    axes[0].plot(list(results),[v["inertia"] for v in results.values()],marker="o",color="#5955be")
    axes[0].set(xlabel="Số cụm",ylabel="Inertia",title="Elbow")
    axes[1].plot(list(results),[v["silhouette"] for v in results.values()],marker="o",color="#39958a")
    axes[1].set(xlabel="Số cụm",ylabel="Silhouette",title="Chất lượng phân cụm")
    axes[2].scatter(coords[:,0],coords[:,1],c=km.labels_,cmap="viridis",alpha=.65,s=10)
    axes[2].set(xlabel="PC1",ylabel="PC2",title="Trực quan PCA")
    figure=figures/f"{category}-clustering.png"
    fig.savefig(figure,dpi=160)
    plt.close(fig)
    return {"task":"clustering:"+category,"name":"K-Means","version":version,"data_mode":"live",
            "training_date":datetime.now(timezone.utc).isoformat(),"feature_schema":columns,
            "rows":len(clean),"metrics":results,"hyperparameters":{"selected_k":int(chosen),"n_init":10},
            "preprocessor":"Điền median và StandardScaler","profiles":profiles,
            "artifact":dest.relative_to(ROOT).as_posix(),"checksum":hashlib.sha256(dest.read_bytes()).hexdigest(),
            "figure":figure.relative_to(ROOT).as_posix(),"quality_pass":results[chosen]["silhouette"]>=.25}


def run_training(run_id:str|None=None) -> str:
    """Ghi model metadata chỉ khi hoàn tất huấn luyện và sinh artifact."""
    import matplotlib
    matplotlib.use("Agg")
    run_id=run_id or uuid.uuid4().hex
    with SessionLocal.begin() as db:
        row=db.get(TrainingRun,run_id,with_for_update=True)
        if row is None:
            db.add(TrainingRun(id=run_id,status="running"))
        elif row.status=="pending":
            row.status="running"
        else:
            return run_id
    version=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+run_id[:6]
    destination=ROOT_ARTIFACTS/version
    destination.mkdir(parents=True,exist_ok=True)
    figures=ROOT/"reports"/"figures"/version
    figures.mkdir(parents=True,exist_ok=True)
    successes,failures=[],[]
    try:
        with SessionLocal() as db:
            data=dataset(db)
        if not data.empty:
            table=table_csv(data)
            checksum=hashlib.sha256(table).hexdigest()
            (destination/"dataset.csv").write_bytes(table)
            for category,frame in data.groupby("category"):
                routines=[fit_regression,fit_clusters] if category in ("cpu","gpu") else [fit_regression]
                for func in routines:
                    try:
                        result=func(frame,category,version,destination,figures)
                        result["dataset_version"]=checksum
                        result["source_exclusions"]=list(REFERENCE_ONLY_RETAILERS)
                        write_metadata(destination/(result["task"].replace(":","-")+".json"),result)
                        successes.append(result)
                    except Exception as exc:
                        log.exception("Huấn luyện %s %s thất bại",func.__name__,category)
                        failures.append(f"{category}/{func.__name__}: {type(exc).__name__}")
        with SessionLocal.begin() as db:
            for old in db.scalars(select(ModelVersion).where(ModelVersion.active.is_(True))):
                if old.task.startswith(("price_estimation:","clustering:","forecast_benchmark:")) and not old.metadata_json.get("source_exclusions"):
                    old.active=False
            db.flush()
            for data in successes:
                active=db.scalar(select(ModelVersion).where(ModelVersion.task==data["task"],ModelVersion.active.is_(True)))
                registered=ModelVersion(task=data["task"],version=version,data_mode=data["data_mode"],
                                        active=active is None and data["quality_pass"],metadata_json=data)
                db.add(registered)
                db.flush()
                for name,metric in data["metrics"].items():
                    if data["task"].startswith("clustering:"):
                        db.add(ModelMetric(model_id=registered.id,method=f"K-Means k={name}",split="all",values=metric))
                    else:
                        for split in ("validation","test"):
                            if split in metric:
                                db.add(ModelMetric(model_id=registered.id,method=name,split=split,values=metric[split]))
        with SessionLocal() as db:
            forecasts=materialize(db)
            from ml.forecast_tree import train_tree
            tree=train_tree(db,version,destination)
            if tree:
                write_metadata(destination/"forecast-lightgbm.json",tree.metadata_json)
                db.commit()
        with SessionLocal.begin() as db:
            row=db.get(TrainingRun,run_id)
            row.status="partial" if successes and failures else "success" if successes or forecasts else "failed"
            row.message=f"{len(successes)+int(bool(tree))} phiên bản đánh giá, {forecasts} chuỗi dự báo." + (" "+", ".join(failures) if failures else "")
    except Exception as exc:
        log.exception("Huấn luyện %s lỗi",run_id)
        with SessionLocal.begin() as db:
            row=db.get(TrainingRun,run_id)
            row.status,row.message="failed",type(exc).__name__
    print(f"Huấn luyện {run_id}: {len(successes)} mô hình đã đánh giá.")
    return run_id


if __name__=="__main__":
    logging.basicConfig(level=logging.INFO)
    run_id=run_training()
    with SessionLocal() as db:
        row=db.get(TrainingRun,run_id)
        print(row.status,row.message)
        raise SystemExit(int(row.status=="failed"))
