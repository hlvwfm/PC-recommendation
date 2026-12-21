"""Dự báo đa kỳ dựa trên chuỗi theo ngày với walk-forward validation."""
from datetime import date, timedelta
from math import sqrt
from statistics import mean, median

from sqlalchemy import select

from backend.app.catalog import history
from backend.app.database import MODE
from backend.app.models import Forecast, ModelVersion
from backend.app.source_rights import REFERENCE_ONLY_RETAILERS, reference_only, reference_only_products


def last(values: list[int], horizon:int) -> int:
    return values[-1]


def moving(values: list[int], horizon:int) -> int:
    return round(mean(values[-7:]))


def seasonal(values: list[int], horizon:int) -> int:
    return round(median(values[-7+(horizon-1)%7::-7][:6]))


def damped(values: list[int], horizon:int) -> int:
    level, slope = float(values[0]), 0.0
    for value in values[1:]:
        old = level
        level = 0.25*value + 0.75*(level+0.88*slope)
        slope = 0.10*(level-old) + 0.90*0.88*slope
    return max(1,round(level+slope*sum(0.88**t for t in range(1,horizon+1))))


METHODS = {"Naive":last,"Moving Average":moving,"Seasonal Naive":seasonal,"Damped Holt":damped}
HORIZONS = (7,14,30)
VERSION = "walk-forward-v1"


def forecast_points(points: list[dict]) -> dict | None:
    days = [p["date"] for p in points]
    values = [p["price"] for p in points]
    if len(values) < 65 or any(b-a != timedelta(days=1) for a,b in zip(days,days[1:])):
        return None
    metrics = {}
    errors = {}
    for name, method in METHODS.items():
        metrics[name],errors[name] = {},[]
        for horizon in HORIZONS:
            actual, predicted = [],[]
            for end in range(max(28,len(values)-horizon-49),len(values)-horizon,7):
                actual.append(values[end+horizon])
                predicted.append(method(values[:end+1],horizon))
            diffs = [abs(a-b) for a,b in zip(actual,predicted)]
            if not diffs:
                return None
            errors[name].extend(diffs)
            metrics[name][str(horizon)] = {
                "mae":round(mean(diffs)), "rmse":round(sqrt(mean(d*d for d in diffs))),
                "smape":round(mean(2*abs(a-b)/(abs(a)+abs(b)) for a,b in zip(actual,predicted))*100,2),
                "folds":len(diffs)
            }
    chosen = min(METHODS, key=lambda name:mean(m["smape"] for m in metrics[name].values()))
    method = METHODS[chosen]
    residuals = sorted(errors[chosen])
    tolerance = residuals[min(len(residuals)-1,int(len(residuals)*0.9))]
    output = []
    for horizon in range(1,31):
        value = method(values,horizon)
        output.append(dict(date=(days[-1]+timedelta(days=horizon)).isoformat(), price=value, horizon=horizon,
                           lower=max(1,value-tolerance), upper=value+tolerance,
                           change_pct=round((value/values[-1]-1)*100,1)))
    return {"status":"available","model":chosen,"version":VERSION,"generated_from":days[-1].isoformat(),
            "sample_days":len(values),"current_price":values[-1],"predictions":output,"metrics":metrics,
            "interval_type":"Biên sai số kinh nghiệm từ backtest"}


def get_forecast(db,component_id:int) -> dict:
    if reference_only(db,component_id):
        return {"component_id":component_id,"is_synthetic":MODE=="demo","sample_days":0,"status":"insufficient",
                "message":"Sản phẩm có nguồn đang giới hạn sử dụng cho tham chiếu giá."}
    past = history(db,component_id,120,MODE)
    points = past["points"]
    synthetic = MODE=="demo"
    cached = db.get(Forecast,(component_id,synthetic))
    data = cached.series if cached and points and cached.series.get("generated_from")==points[-1]["date"].isoformat() else forecast_points(points)
    base = {"component_id":component_id,"is_synthetic":synthetic,"sample_days":len(points)}
    if data:
        return {**base,**data}
    return {**base,"status":"insufficient","message":"Chưa đủ dữ liệu dự báo. Cần ít nhất 65 ngày liên tục có quan sát."}


def materialize(db) -> int:
    from datetime import datetime
    from backend.app.models import DailyPrice
    from sqlalchemy import func
    synthetic = MODE=="demo"
    row = db.scalar(select(ModelVersion).where(ModelVersion.task==f"price_forecasting:{MODE}",ModelVersion.version==VERSION))
    if not row:
        row=ModelVersion(task=f"price_forecasting:{MODE}",version=VERSION,data_mode=MODE,active=True,
                         metadata_json={"algorithms":list(METHODS),"horizons":HORIZONS,"validation":"walk-forward",
                                        "source_exclusions":list(REFERENCE_ONLY_RETAILERS)})
        db.add(row)
        db.flush()
    candidates = db.execute(select(DailyPrice.component_id).where(DailyPrice.is_synthetic==synthetic,
                            ~DailyPrice.component_id.in_(reference_only_products()))
                           .group_by(DailyPrice.component_id).having(func.count()>=65)).scalars()
    count=0
    for component_id in list(candidates):
        result=get_forecast(db,component_id)
        if result["status"]=="available":
            db.merge(Forecast(component_id=component_id,is_synthetic=synthetic,model_version=row.id,
                              generated_at=datetime.now(),series=result))
            count+=1
    db.commit()
    return count
