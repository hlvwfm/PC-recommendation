"""So sánh dự báo LightGBM trực tiếp theo chân trời trên dữ liệu theo ngày."""
from collections import defaultdict
from datetime import timedelta
from statistics import mean

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sqlalchemy import select

from backend.app.database import MODE, ROOT
from backend.app.models import DailyPrice, ModelMetric, ModelVersion
from backend.app.source_rights import REFERENCE_ONLY_RETAILERS, reference_only_products
from ml.forecast import HORIZONS


def train_tree(db, version, destination):
    synthetic=MODE=="demo"
    all_rows=db.execute(select(DailyPrice.component_id,DailyPrice.day,DailyPrice.price_min)
                        .where(DailyPrice.is_synthetic==synthetic,~DailyPrice.component_id.in_(reference_only_products())).order_by(DailyPrice.component_id,DailyPrice.day))
    series=defaultdict(list)
    for cid,day,price in all_rows:
        series[cid].append((day,price))
    metrics,estimators,columns={}, {}, []
    for horizon in HORIZONS:
        samples=[]
        for values in series.values():
            for i in range(30,len(values)-horizon):
                first=values[i-30][0]
                day,current=values[i]
                target,actual=values[i+horizon]
                if target-first != timedelta(days=30+horizon):
                    continue
                history=[p for _,p in values[i-30:i+1]]
                samples.append({"day":day,"target":target,"price":current,"actual":actual,
                    **{f"lag{n}":history[-1-n]/current for n in (1,7,14,30)},
                    "moving7":mean(history[-7:])/current,"std7":float(np.std(history[-7:]))/current,
                    "weekday":target.weekday(),"month":target.month})
        if len(samples)<100:
            continue
        frame=pd.DataFrame(samples)
        target_days=sorted(frame["target"].unique())
        if len(target_days)<30:
            continue
        cutoff=target_days[int(len(target_days)*.65)]
        validation_end=target_days[int(len(target_days)*.8)]
        train=frame[frame["target"]<cutoff]
        validate=frame[(frame["day"]>=cutoff)&(frame["target"]<validation_end)]
        test=frame[frame["day"]>=validation_end]
        # Reserve an adequate look-ahead gap before the test origin for longer horizons.
        if len(test)<50:
            end=target_days[max(1,len(target_days)-horizon-7)]
            train=frame[frame["target"]<end]
            test=frame[frame["day"]>=end]
        if len(train)<60 or len(test)<50:
            continue
        columns=["lag1","lag7","lag14","lag30","moving7","std7","weekday","month"]
        model=LGBMRegressor(n_estimators=75,num_leaves=15,max_depth=4,learning_rate=.06,
                            random_state=42,n_jobs=2,verbosity=-1)
        model.fit(train[columns],train["actual"]/train["price"])
        predictions=np.maximum(1,model.predict(test[columns])*test["price"].to_numpy())
        actual=test["actual"].to_numpy()
        def score(values):
            diffs=np.abs(values-actual)
            return {"mae":round(float(diffs.mean()),2),"rmse":round(float(np.sqrt(np.mean(diffs**2))),2),
                    "smape":round(float(np.mean(2*diffs/(values+actual))*100),2),
                    "direction_accuracy":round(float(np.mean(np.sign(values-test["price"])==np.sign(actual-test["price"]))),4)}
        metrics[str(horizon)]={"LightGBM":score(predictions),"Naive":score(test["price"].to_numpy()),
                               "Moving Average":score((test["price"]*test["moving7"]).to_numpy()),
                               "train_rows":len(train),"test_rows":len(test),"validation_rows":len(validate),
                               "test_start":str(test["day"].min())}
        estimators[str(horizon)]=model
    if not estimators:
        return None
    artifact=destination/f"forecast-lightgbm-{MODE}.joblib"
    joblib.dump({"features":columns,"horizons":estimators},artifact)
    quality=all(p["LightGBM"]["mae"]<p["Naive"]["mae"] for p in metrics.values())
    row=ModelVersion(task=f"forecast_benchmark:{MODE}",version=version,active=False,data_mode=MODE,
                     metadata_json={"name":"LightGBM trực tiếp đa kỳ","version":version,"feature_schema":columns,
                       "validation":"Huấn luyện theo thời gian, khoảng cách đủ chân trời giữa target train và mốc dự báo test.",
                       "metrics":metrics,"artifact":artifact.relative_to(ROOT).as_posix(),"quality_pass":quality,
                       "source_exclusions":list(REFERENCE_ONLY_RETAILERS)})
    db.add(row)
    db.flush()
    for horizon,evaluations in metrics.items():
        for method in ("LightGBM","Naive","Moving Average"):
            db.add(ModelMetric(model_id=row.id,method=f"{method} {horizon}d",split="test",values=evaluations[method]))
    return row
