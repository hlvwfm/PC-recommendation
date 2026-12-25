"""Dự báo giá sau 7, 14 và 30 ngày. Mỗi sản phẩm có quá ít ngày để tự kiểm tra, nên các phương pháp được
so sánh trên tất cả sản phẩm cùng lúc: đứng tại từng ngày trong quá khứ, chỉ dùng giá đến ngày đó để dự báo."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import delete, func, insert, select

from backend.app.catalog import history
from backend.app.database import MODE
from backend.app.models import Component, DailyPrice, Forecast, ModelVersion
from backend.app.source_rights import REFERENCE_ONLY_RETAILERS, reference_only, reference_only_products


# Mỗi phương pháp nhận bảng giá: mỗi hàng một sản phẩm, mỗi cột một ngày, cột cuối là ngày dự báo.
def last(values: np.ndarray, horizon:int) -> np.ndarray:
    return values[:,-1]


def moving(values: np.ndarray, horizon:int) -> np.ndarray:
    return values[:,-7:].mean(axis=1)


def seasonal(values: np.ndarray, horizon:int) -> np.ndarray:
    return np.median(values[:,-7+(horizon-1)%7::-7][:,:6],axis=1)


def damped(values: np.ndarray, horizon:int) -> np.ndarray:
    level, slope = values[:,0], 0.0
    for value in values[:,1:].T:
        old = level
        level = 0.25*value + 0.75*(level+0.88*slope)
        slope = 0.10*(level-old) + 0.90*0.88*slope
    return np.maximum(1,level+slope*sum(0.88**t for t in range(1,horizon+1)))


METHODS = {"Naive":last,"Moving Average":moving,"Seasonal Naive":seasonal,"Damped Holt":damped}
HORIZONS = (7,14,30)
VERSION = "pooled-walk-forward-v2"
WINDOW = 120
MIN_DAYS = 14   # số ngày có giá tối thiểu trước ngày dự báo
FINAL_DAYS = 7  # các ngày cuối chỉ dùng để tính sai số cuối cùng, không dùng để chọn phương pháp
COVERAGE = 0.95


def daily(prices: pd.DataFrame) -> pd.DataFrame:
    """Đủ mọi ngày theo lịch, ngày không có giá để trống."""
    prices = prices.set_axis(pd.to_datetime(prices.columns),axis=1)
    return prices.reindex(columns=pd.date_range(prices.columns.min(),prices.columns.max())).astype(float)


def fill(table: pd.DataFrame) -> np.ndarray:
    """Ngày trống lấy giá gần nhất trước đó. Trước ngày có giá đầu tiên thì lấy giá đầu tiên."""
    return table.ffill(axis=1).bfill(axis=1).to_numpy()


def changed(values: np.ndarray) -> np.ndarray:
    return values.min(axis=1)!=values.max(axis=1)


def split(seen: np.ndarray, horizon:int) -> tuple[list,list]:
    """Các bộ (ngày dự báo, ngày cần đoán, sản phẩm có giá ở cả hai ngày) để chọn phương pháp và để tính sai số cuối cùng.
    Bỏ ngày thiếu cả một cửa hàng, vì giá thấp nhất của sản phẩm khi đó tăng giả rồi giảm lại."""
    counts, known = seen.sum(axis=0), seen.cumsum(axis=1)
    complete = [int(day) for day in np.flatnonzero(counts>=0.95*np.median(counts))]
    parts = []
    for targets in (complete[:-FINAL_DAYS],complete[-FINAL_DAYS:]):
        pairs = [(day-horizon,day,seen[:,day-horizon]&seen[:,day]&(known[:,day-horizon]>=MIN_DAYS)) for day in targets if day-horizon in complete]
        parts.append([pair for pair in pairs if pair[2].any()])
    return parts[0],parts[1]


def replay(values: np.ndarray, pairs: list, horizon:int) -> tuple[pd.DataFrame,dict]:
    """Dự báo lại tại từng ngày trong quá khứ. Trả về giá lúc đó, giá thật sau horizon ngày và dự báo của từng phương pháp."""
    facts = pd.DataFrame({"current":np.concatenate([values[rows,origin] for origin,_,rows in pairs]),
                          "actual":np.concatenate([values[rows,target] for _,target,rows in pairs]),
                          "changed_before":np.concatenate([changed(values[rows,:origin+1]) for origin,_,rows in pairs])})
    return facts,{name:np.concatenate([method(values[rows,:origin+1],horizon) for origin,_,rows in pairs]) for name,method in METHODS.items()}


def score(facts: pd.DataFrame, predicted: np.ndarray) -> dict:
    """Sai số chung và theo nhóm. Nhóm price_moved được chọn theo kết quả nên giữ nguyên giá luôn sai ở đó, chỉ để tham khảo."""
    diffs = np.abs(predicted-facts["actual"].to_numpy())
    relative = 200*diffs/(predicted+facts["actual"].to_numpy())
    groups = {"all":np.full(len(facts),True),"changed_before":facts["changed_before"].to_numpy(),
              "price_moved":(facts["actual"]!=facts["current"]).to_numpy()}
    return {name:{"mae":round(float(diffs[rows].mean())),"rmse":round(float(np.sqrt((diffs[rows]**2).mean()))),
                  "smape":round(float(relative[rows].mean()),3),"rows":int(rows.sum())} for name,rows in groups.items() if rows.any()}


def evaluate(prices: pd.DataFrame) -> dict | None:
    """Chọn phương pháp cho từng kỳ hạn và đo sai số. prices: hàng là sản phẩm, cột là ngày, ô trống là không có giá."""
    if prices.empty:
        return None
    table = daily(prices)
    seen, values = table.notna().to_numpy(), fill(table)
    report, latest = {}, 0
    for horizon in HORIZONS:
        chosen_on, final_on = split(seen,horizon)
        if not chosen_on or not final_on:
            return None
        latest = max(latest,final_on[-1][1])
        past, guesses = replay(values,chosen_on,horizon)
        final, final_guesses = replay(values,final_on,horizon)
        selection = {name:score(past,guess) for name,guess in guesses.items()}
        best = min(METHODS,key=lambda name:selection[name]["all"]["smape"])
        for facts,guess in ((past,guesses[best]),(final,final_guesses[best])):
            facts["off"], facts["moved"] = np.abs(facts["actual"]/guess-1), facts["actual"]!=facts["current"]
        groups = {}
        for group,flag in (("changed",True),("steady",False)):
            rows, check = past[past["changed_before"]==flag], final[final["changed_before"]==flag]
            rows = past if rows.empty else rows
            margin = float(rows["off"].quantile(COVERAGE))
            groups[group] = {"margin":round(margin,4),"changed_share":round(float(rows["moved"].mean()),4),"rows":len(rows)}
            if len(check):
                groups[group]["final"] = {"coverage":round(float((check["off"]<=margin+1e-9).mean()),4),
                                          "changed_share":round(float(check["moved"].mean()),4),"rows":len(check)}
        report[str(horizon)] = {"method":best,"selection_days":len(chosen_on),"final_days":len(final_on),"selection":selection,
                                "final":{name:score(final,guess) for name,guess in final_guesses.items()},"groups":groups}
    return {"products":len(table),"first_day":table.columns[0].date().isoformat(),"last_day":table.columns[latest].date().isoformat(),
            "horizons":report}


def forecast_points(points: list[dict], report: dict) -> dict | None:
    """Dự báo cho một sản phẩm bằng phương pháp và biên sai số đã đo trong report."""
    days = [p["date"] for p in points]
    # Giá cũ hơn ngày cuối quá 7 ngày thì ngày được dự báo đã qua.
    if len(points)<MIN_DAYS or days[-1]<date.fromisoformat(report["last_day"])-timedelta(days=7):
        return None
    values = fill(daily(pd.DataFrame([[p["price"] for p in points]],columns=days)))
    current, moved = points[-1]["price"], bool(changed(values)[0])
    output, used = [], []
    for horizon in range(1,31):
        tested = report["horizons"][str(next(h for h in HORIZONS if horizon<=h))]
        group = tested["groups"]["changed" if moved else "steady"]
        value = round(float(METHODS[tested["method"]](values,horizon)[0]))
        used.append(tested["method"])
        output.append(dict(date=(days[-1]+timedelta(days=horizon)).isoformat(), price=value, horizon=horizon,
                           lower=min(value,round(round(value*(1-group["margin"])),-3)), upper=max(value,round(round(value*(1+group["margin"])),-3)),
                           change_pct=round((value/current-1)*100,1), changed_share=group["changed_share"]))
    return {"status":"available","model":", ".join(dict.fromkeys(used)),"version":VERSION,"generated_from":days[-1].isoformat(),
            "sample_days":len(points),"current_price":current,"price_changed":moved,"predictions":output,
            "interval_type":"Khoảng chứa 95% giá thật khi thử lại trên các ngày trước. changed_share là tỷ lệ sản phẩm tương tự đã đổi giá sau số ngày đó."}


def get_forecast(db,component_id:int) -> dict:
    if reference_only(db,component_id):
        return {"component_id":component_id,"is_synthetic":MODE=="demo","sample_days":0,"status":"insufficient",
                "message":"Sản phẩm có nguồn đang giới hạn sử dụng cho tham chiếu giá."}
    points = history(db,component_id,WINDOW,MODE)["points"]
    synthetic = MODE=="demo"
    base = {"component_id":component_id,"is_synthetic":synthetic,"sample_days":len(points)}
    cached = db.get(Forecast,(component_id,synthetic))
    if cached and points and cached.series.get("generated_from")==points[-1]["date"].isoformat():
        return {**base,**cached.series}
    report = db.scalar(select(ModelVersion.metadata_json).where(ModelVersion.task==f"price_forecasting:{MODE}",ModelVersion.version==VERSION))
    data = forecast_points(points,report) if report else None
    if data:
        return {**base,**data}
    return {**base,"status":"insufficient","message":f"Chưa đủ dữ liệu dự báo. Cần ít nhất {MIN_DAYS} ngày có giá và giá gần đây." if report else "Chưa có dự báo giá."}


def read_prices(db) -> pd.DataFrame:
    """Giá thấp nhất theo ngày của các sản phẩm được phép dự báo, trong cùng khoảng ngày với get_forecast."""
    synthetic = MODE=="demo"
    end = db.scalar(select(func.max(DailyPrice.day)).where(DailyPrice.is_synthetic==synthetic))
    if end is None:
        return pd.DataFrame()
    rows = db.execute(select(DailyPrice.component_id,DailyPrice.day,DailyPrice.price_min).join(Component,Component.id==DailyPrice.component_id)
                      .where(DailyPrice.is_synthetic==synthetic,DailyPrice.day>end-timedelta(days=WINDOW),Component.active.is_(True),
                             ~DailyPrice.component_id.in_(reference_only_products()))).all()
    return pd.DataFrame(rows,columns=["component_id","day","price"]).pivot(index="component_id",columns="day",values="price")


def materialize(db) -> int:
    from datetime import datetime
    synthetic = MODE=="demo"
    prices = read_prices(db)
    report = evaluate(prices)
    if not report:
        return 0
    task = f"price_forecasting:{MODE}"
    for old in db.scalars(select(ModelVersion).where(ModelVersion.task==task,ModelVersion.version!=VERSION)):
        old.active = False
    row = db.scalar(select(ModelVersion).where(ModelVersion.task==task,ModelVersion.version==VERSION))
    if not row:
        row = ModelVersion(task=task,version=VERSION,data_mode=MODE,active=True)
        db.add(row)
    row.metadata_json = {"algorithms":list(METHODS),"validation":"walk-forward trên tất cả sản phẩm",
                         "source_exclusions":list(REFERENCE_ONLY_RETAILERS),**report}
    db.flush()
    found = []
    for component_id,prices_of in prices.iterrows():
        known = prices_of.dropna()
        data = forecast_points([{"date":day,"price":int(price)} for day,price in known.items()],report)
        if data:
            found.append({"component_id":component_id,"is_synthetic":synthetic,"model_version":row.id,
                          "generated_at":datetime.now(),"series":data})
    db.execute(delete(Forecast).where(Forecast.is_synthetic==synthetic))
    if found:
        db.execute(insert(Forecast),found)
    db.commit()
    return len(found)
