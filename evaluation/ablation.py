"""Tắt từng cơ chế của bộ gợi ý, chạy lại 20 yêu cầu chính và đếm lỗi. Chỉ đọc cơ sở dữ liệu.

python -m evaluation.ablation
"""
from multiprocessing import Pool
from statistics import mean

import recommendation.service as service
from backend.app.database import SessionLocal
from recommendation.performance import GAMING, cpu_game, gpu_points
from recommendation.power import RESERVE_W, cpu_watts, gpu_watts
from . import CASES, FULL_SOLVE, save

SWITCHES = {
    "Đầy đủ":{},
    "Bỏ các cặp xung đột":{"pair_checks":lambda *args:[],"doubtful_pair":lambda *args:False,"cooling_rule":lambda *args:{"status":"compatible"}},
    "Bỏ ràng buộc công suất":{"RESERVE_W":-10**6},
    "Bỏ cân bằng CPU và GPU":{"GAMING":set()},
    "Bỏ mức giá sàn của GPU":{"gpu_price_floors":lambda db:{}},
    "Bỏ ứng viên không bị lấn át":{"frontier":lambda items:[]},
    "Bỏ điểm thưởng thông số rõ ràng":{"EVIDENCE_W":0},
}


def run(switch: str, budget: int, use: str) -> dict:
    patch = SWITCHES[switch]
    original = {key:getattr(service,key) for key in ("pricing",*patch)}
    solved = []
    service.SOLVE_SECONDS = FULL_SOLVE

    def pricing(db, body):
        result = original["pricing"](db,body)
        if len(result["items"])==8:
            solved.append(result)
        return result

    for key,value in {"pricing":pricing,**patch}.items():
        setattr(service,key,value)
    try:
        with SessionLocal() as db:
            builds = service.recommendations(db,service.RecommendRequest(budget=budget*10**6,use_case=use))["builds"]
    finally:
        for key,value in original.items():
            setattr(service,key,value)
    row = {"solved":len(solved),"returned":len(builds),"confirmed":0,"incompatible":0,"under_powered":0,"unbalanced":0,
           "scores":{build["title"]:build["score"] for build in builds}}
    for result in solved:
        part = {item["category"]:item for item in result["items"]}
        row["confirmed"] += result["status"]=="compatible"
        row["incompatible"] += any(check["status"]=="incompatible" and check["key"] not in {"psu","budget"} for check in result["checks"])
        row["under_powered"] += cpu_watts(part["cpu"])+gpu_watts(part["gpu"])+RESERVE_W>part["psu"]["specs"]["wattage"]
        row["unbalanced"] += use in GAMING and round(cpu_game(part["cpu"]))<60+round(0.4*gpu_points(part["gpu"]))
    return row


def main() -> None:
    grid = [(switch,*case) for switch in SWITCHES for case in CASES]
    with Pool(6) as pool:
        rows = dict(zip(grid,pool.starmap(run,grid,chunksize=1)))
    output = {}
    for switch in SWITCHES:
        found = {case:rows[(switch,*case)] for case in CASES}
        output[switch] = {key:sum(row[key] for row in found.values()) for key in ("solved","returned","confirmed","incompatible","under_powered","unbalanced")}
        changes = [100*(score/rows[("Đầy đủ",*case)]["scores"][title]-1) for case,row in found.items() for title,score in row["scores"].items()]
        if switch!="Đầy đủ" and len(changes)==60:
            output[switch]["score_change_pct"] = {"mean":round(mean(changes),1),"worst":round(min(changes),1)}
    save("ablation",output)


if __name__=="__main__":
    main()
