"""Đánh giá gợi ý cấu hình trên nhiều ngân sách và nhu cầu. Chỉ đọc cơ sở dữ liệu.

python -m evaluation.builds [số tiến trình]   Chạy 1 tiến trình để đo thời gian phản hồi với đúng giới hạn của website.
"""
import re
import sys
import time
from collections import Counter
from multiprocessing import Pool
from statistics import mean, median

import recommendation.service as service
from backend.app.database import SessionLocal
from recommendation.compatibility import doubtful_pair
from recommendation.power import RESERVE_W, recommended_psu
from . import FULL_SOLVE, MAIN_BUDGETS, MAIN_USES, load, save

BUDGETS = (6,7,8,9,10,12,15,20,25,30,40,60,100)
GROUPS = {"6-12":(6,7,8,9,10,12),"15-20":(15,20),"25-30":(25,30),"40-60":(40,60),"100":(100,)}


def request(budget: int, use: str, solve_seconds: float) -> dict:
    service.SOLVE_SECONDS = solve_seconds
    dropped = 0
    original = service.pricing

    def counted(db, body, *args):
        nonlocal dropped
        result = original(db,body,*args)
        # Bộ tối ưu không được tạo ra cấu hình mà bước kiểm tra cuối phải loại.
        dropped += len(result["items"])>=7 and (result["status"]=="incompatible" or result["remaining"] is None or result["remaining"]<0)
        return result

    service.pricing = counted
    try:
        with SessionLocal() as db:
            start = time.perf_counter()
            builds = service.recommendations(db,service.RecommendRequest(budget=budget*10**6,use_case=use))["builds"]
            seconds = time.perf_counter()-start
    finally:
        service.pricing = original
    rows = []
    for build in builds:
        part = {item["category"]:item for item in build["items"]}
        need, psu = load(part), part["psu"]["specs"]["wattage"]
        claim = re.search(r"trong khoảng (\d+)%",build["explanation"])
        rows.append({"title":build["title"],"total":build["total"],"score":build["score"],"status":build["status"],
                     "parts":{key:item["name"] for key,item in part.items()},
                     "oldest_price":min(str(item["offer"]["observed_at"]) for item in part.values()),
                     "over_budget":build["total"]>budget*10**6,"under_powered":need+RESERVE_W>psu,"below_margin":1.2*need+RESERVE_W>psu,
                     "below_recommended_psu":"gpu" in part and recommended_psu(part["gpu"])>psu,"no_card":"gpu" not in part,
                     "whole_pc_price":any(item["offer"]["whole_pc_only"] for item in part.values()),"shops":len({item["offer"]["retailer"] for item in part.values()}),
                     "doubtful_pair":doubtful_pair(part["cpu"],part["mainboard"]),
                     "false_share":bool(claim) and build["total"]>int(claim[1])*budget*10**4,
                     "checks":dict(Counter(check["status"] for check in build["checks"])),
                     "unknown":[check["key"] for check in build["checks"] if check["status"]=="unknown"]})
    return {"budget":budget,"use":use,"seconds":round(seconds,2),"dropped":dropped,"builds":rows}


def summary(requests: list[dict]) -> dict:
    builds = [(r["budget"],b) for r in requests for b in r["builds"]]
    faults = ("over_budget","under_powered","below_margin","below_recommended_psu","whole_pc_price","doubtful_pair","false_share")
    return {"requests":len(requests),"requests_without_build":sum(not r["builds"] for r in requests),"builds":len(builds),
            "dropped_by_final_check":sum(r["dropped"] for r in requests),"status":dict(Counter(b["status"] for _,b in builds)),
            **{key:sum(b[key] for _,b in builds) for key in faults},"oldest_price":min(b["oldest_price"] for _,b in builds),
            "checks_per_build":{key:round(mean(b["checks"].get(key,0) for _,b in builds),2) for key in ("compatible","warning","unknown")},
            "unknown_rules":dict(Counter(key for _,b in builds for key in b["unknown"]).most_common()),
            "budget_used_pct":{title:round(100*mean(b["total"]/(budget*10**6) for budget,b in builds if b["title"]==title),1)
                               for title in dict.fromkeys(b["title"] for _,b in builds)},
            "different_cpu":len({b["parts"]["cpu"] for _,b in builds}),"different_gpu":len({b["parts"]["gpu"] for _,b in builds if not b["no_card"]}),
            "no_card":sum(b["no_card"] for _,b in builds),"no_card_confirmed":sum(b["no_card"] and b["status"]=="compatible" for _,b in builds),
            "by_shops":dict(sorted(Counter(b["shops"] for _,b in builds).items())),
            "seconds_median":round(median(r["seconds"] for r in requests),2),"seconds_max":max(r["seconds"] for r in requests)}


def main() -> None:
    jobs = int(sys.argv[1]) if len(sys.argv)>1 else 6
    limit = FULL_SOLVE if jobs>1 else service.SOLVE_SECONDS
    grid = [(budget,use,limit) for budget in BUDGETS for use in service.USES if jobs>1 or budget in MAIN_BUDGETS and use in MAIN_USES]
    with Pool(jobs) as pool:
        results = pool.starmap(request,grid,chunksize=1)
    output = {"processes":jobs,"main_60_builds":summary([r for r in results if r["budget"] in MAIN_BUDGETS and r["use"] in MAIN_USES])}
    if jobs>1:
        output["low_budget"] = summary([r for r in results if r["budget"]<=12 and r["use"] in MAIN_USES])
        output["confirmed_by_budget"] = {}
        for name,budgets in GROUPS.items():
            found = [b["status"]=="compatible" for r in results if r["budget"] in budgets for b in r["builds"]]
            output["confirmed_by_budget"][name] = f"{sum(found)}/{len(found)} ({sum(found)/len(found):.0%})"
    save("builds" if jobs>1 else "builds_time",output)
    for name in ("main_60_builds","low_budget"):
        found = output.get(name,{})
        assert not any(found.get(key) for key in ("dropped_by_final_check","over_budget","below_margin","below_recommended_psu","whole_pc_price","doubtful_pair","false_share")), name
    assert output["main_60_builds"]["builds"]==60


if __name__=="__main__":
    main()
