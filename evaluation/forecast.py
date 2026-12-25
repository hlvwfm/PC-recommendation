"""Sai số dự báo giá sau 7, 14 và 30 ngày trên mọi sản phẩm. Chỉ đọc cơ sở dữ liệu.

python -m evaluation.forecast
"""
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor

from backend.app.database import SessionLocal
from ml.forecast import MIN_DAYS, changed, daily, evaluate, fill, read_prices, replay, score, split
from . import save


def features(values: np.ndarray, origin: int, rows: np.ndarray) -> pd.DataFrame:
    recent = values[rows,origin-MIN_DAYS+1:origin+1]
    now = recent[:,-1]
    return pd.DataFrame(np.c_[recent[:,[-2,-4,-8,-14]]/now[:,None],recent[:,-7:].mean(axis=1)/now,recent.std(axis=1)/now,
                 (np.diff(recent,axis=1)!=0).sum(axis=1),np.log(now)])


def tree(prices: pd.DataFrame) -> dict:
    """LightGBM so với giữ nguyên giá trên cùng các ngày. Tại mỗi ngày dự báo chỉ học từ giá đã biết đến ngày đó."""
    table = daily(prices)
    seen, values = table.notna().to_numpy(), fill(table)
    output = {}
    for horizon in (7,14):  # kỳ 30 ngày không đủ ngày để vừa học vừa kiểm tra
        parts = split(seen,horizon)
        for part,pairs in zip(("selection","final"),parts):
            used, guesses = [], []
            for origin,target,rows in pairs:
                known = [pair for pair in parts[0]+parts[1] if pair[1]<=origin]
                if len(known)<7:
                    continue
                # Sai số tuyệt đối, vì đa số giá không đổi. Chặn tỷ lệ để giá ghi sai không chi phối.
                model = LGBMRegressor(objective="l1",n_estimators=75,num_leaves=15,max_depth=4,learning_rate=.06,random_state=42,n_jobs=2,verbosity=-1)
                model.fit(pd.concat([features(values,o,r) for o,_,r in known]),
                          np.concatenate([np.clip(values[r,t]/values[r,o],.5,2) for o,t,r in known]))
                used.append((origin,target,rows))
                guesses.append(model.predict(features(values,origin,rows))*values[rows,origin])
            facts, simple = replay(values,used,horizon)
            guess = np.concatenate(guesses)
            output.setdefault(str(horizon),{})[part] = {
                "days":len(used),"LightGBM":score(facts,guess),"Naive":score(facts,simple["Naive"]),
                "rows_differing_over_half_pct":int((np.abs(guess/facts["current"]-1)>.005).sum())}
    return output


def main() -> None:
    with SessionLocal() as db:
        prices = read_prices(db)
    report = evaluate(prices)
    # Ngày cuối có nhiều giá đổi hơn hẳn ngày thường, nên đo lại khi bỏ ngày đó.
    shorter = evaluate(prices.iloc[:,:-1])["horizons"]
    days = fill(daily(prices))
    changes = (np.diff(days,axis=1)!=0).sum(axis=0)
    save("forecast",{**report,"never_changed_share":round(float(1-changed(days).mean()),4),
                     "changes_per_day":{"median":float(np.median(changes)),"last_day":int(changes[-1])},
                     "without_last_day":{h:{"method":r["method"],"final":r["final"][r["method"]]["all"]} for h,r in shorter.items()},
                     "lightgbm":tree(prices)},hide="horizons")


if __name__=="__main__":
    main()
