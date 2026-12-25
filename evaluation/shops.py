"""Đo cái giá của việc mua ở ít cửa hàng và của việc chỉ dùng giá mua lẻ được. Chỉ đọc cơ sở dữ liệu.

Chỉ so cấu hình đầu tiên của mỗi yêu cầu, vì hai cấu hình sau còn phải khác cấu hình trước nên không so công bằng được.

python -m evaluation.shops
"""
from collections import Counter
from multiprocessing import Pool
from statistics import mean

from sqlalchemy import false

import recommendation.service as service
from backend.app.database import SessionLocal
from . import CASES, FULL_SOLVE, save

# (giới hạn số cửa hàng, có bỏ giá chỉ dành cho cả bộ PC hay không, chỉ chọn món còn hàng)
RULES = {"Mọi giá, không giới hạn":(None,False,False),"Giá mua lẻ, không giới hạn":(None,True,False),
         "Giá mua lẻ, tối đa 3 cửa hàng":(3,True,False),"Giá mua lẻ, tối đa 2 cửa hàng":(2,True,False),
         "Giá mua lẻ, chỉ món còn hàng":(None,True,True)}
BASE = "Giá mua lẻ, không giới hạn"


def run(rule: str, budget: int, use: str) -> dict | None:
    limit, sold_alone, in_stock = RULES[rule]
    service.SOLVE_SECONDS = FULL_SOLVE
    original = service.whole_pc_only
    if not sold_alone:
        service.whole_pc_only = false
    try:
        with SessionLocal() as db:
            builds = service.recommendations(db,service.RecommendRequest(budget=budget*10**6,use_case=use,max_shops=limit,in_stock_only=in_stock))["builds"]
    finally:
        service.whole_pc_only = original
    if not builds:
        return None
    first = builds[0]
    assert not in_stock or all(item["offer"]["stock"]=="in" for build in builds for item in build["items"])
    return {"score":first["score"],"total":first["total"],"confirmed":first["status"]=="compatible",
            "shops":len({item["offer"]["retailer"] for item in first["items"]})}


def main() -> None:
    grid = [(rule,*case) for rule in RULES for case in CASES]
    with Pool(6) as pool:
        rows = dict(zip(grid,pool.starmap(run,grid,chunksize=1)))
    output = {}
    for rule,(limit,*_) in RULES.items():
        found = {case:row for case in CASES if (row:=rows[(rule,*case)])}
        change = lambda key:[100*(row[key]/rows[(BASE,*case)][key]-1) for case,row in found.items() if rows[(BASE,*case)]]
        output[rule] = {"found":f"{len(found)}/{len(CASES)}","confirmed":sum(row["confirmed"] for row in found.values()),
                        "score_change_pct":{"mean":round(mean(change("score")),1),"worst":round(min(change("score")),1)},
                        "price_change_pct":round(mean(change("total")),1),"by_shops":dict(sorted(Counter(row["shops"] for row in found.values()).items()))}
        assert limit is None or all(row["shops"]<=limit for row in found.values()), rule
    save("shops",output)


if __name__=="__main__":
    main()
