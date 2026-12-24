"""Đánh giá mô hình giá trên 20 lần chia theo nhóm, so với hai mốc trung vị và đầu vào cũ. Chỉ đọc cơ sở dữ liệu, không lưu mô hình."""
import hashlib
import json

import numpy as np
from joblib import Parallel, delayed
from sklearn.model_selection import GroupShuffleSplit

from backend.app.database import ROOT, SessionLocal
from ml.train import FEATURES, dataset, estimators, evaluate, input_columns, lookup_median, price_model, table_csv

SPLITS=20
OLD="Random Forest, đầu vào cũ"


def compare(frame,category:str) -> dict:
    numbers,texts=input_columns(frame,category)
    scores={}
    for train_idx,test_idx in GroupShuffleSplit(n_splits=SPLITS,test_size=.15,random_state=1).split(frame,groups=frame["group"]):
        train,test=frame.iloc[train_idx],frame.iloc[test_idx]
        variants={name:(regressor,numbers,texts) for name,regressor in estimators().items()}
        variants[OLD]=(estimators()["Random Forest"],[col for col in numbers if col in FEATURES[category]],["brand"])
        predictions={"Trung vị chung":np.full(len(test),train["price"].median()),"Trung vị theo thông số chính":lookup_median(train,test,category)}
        for name,(regressor,nums,cols) in variants.items():
            predictions[name]=np.maximum(1,price_model(regressor,nums,cols).fit(train[nums+cols],train["price"]).predict(test[nums+cols]))
        sale=test["on_sale"].to_numpy()
        for name,prediction in predictions.items():
            scores.setdefault(name,[]).append({**evaluate(test["price"],prediction),
                **{"on_sale_"+key:value for key,value in evaluate(test["price"][sale],prediction[sale]).items()}})
    table=scores["Trung vị theo thông số chính"]
    return {"rows":len(frame),"on_sale":int(frame["on_sale"].sum()),"groups":int(frame["group"].nunique()),
            "methods":{name:{**{key:{"mean":round(float(np.mean([v[key] for v in values])),2),"sd":round(float(np.std([v[key] for v in values])),2)} for key in values[0]},
                             "wins_against_lookup":{key:sum(a[key]<b[key] for a,b in zip(values,table)) for key in ("mae","smape","on_sale_mae","on_sale_smape")}}
                       for name,values in scores.items()}}


def main():
    with SessionLocal() as db:
        data=dataset(db)
    frames=[(category,frame.reset_index(drop=True)) for category,frame in data.groupby("category")]
    results=Parallel(n_jobs=len(frames))(delayed(compare)(frame,category) for category,frame in frames)
    output={"dataset_version":hashlib.sha256(table_csv(data)).hexdigest(),"splits":SPLITS,"test_size":.15,"categories":{category:result for (category,_),result in zip(frames,results)}}
    file=ROOT/"reports"/"evaluation"/"repeated_splits.json"
    file.write_text(json.dumps(output,indent=2,ensure_ascii=False),encoding="utf-8")
    for category,result in output["categories"].items():
        print(category,result["rows"],"dòng,",result["groups"],"nhóm")
        for name,m in result["methods"].items():
            print(f"  {name:30} MAE {m['mae']['mean']/1e6:6.2f} ± {m['mae']['sd']/1e6:5.2f} triệu, sMAPE {m['smape']['mean']:5.1f}%, đang bán: "
                  f"MAE {m['on_sale_mae']['mean']/1e6:6.2f}, sMAPE {m['on_sale_smape']['mean']:5.1f}%, thắng bảng trung vị {m['wins_against_lookup']['on_sale_mae']}/{SPLITS}")


if __name__=="__main__":
    main()
