"""So sánh CP-SAT với cách chọn tham lam và chọn ngẫu nhiên trên cùng ứng viên, ràng buộc và điểm hiệu năng. Chỉ đọc cơ sở dữ liệu.

Cách tham lam giống người đi mua: chọn linh kiện tốt nhất của nhóm quan trọng nhất, chừa tiền cho linh kiện rẻ nhất
của các nhóm còn lại, rồi sang nhóm sau. Khi bế tắc thì thử linh kiện kế tiếp, tối đa 20.000 bước.

python -m evaluation.solver
"""
import random
import time
from multiprocessing import Pool

from ortools.sat.python import cp_model

import recommendation.service as service
from backend.app.database import SessionLocal
from recommendation.compatibility import PAIRS, REQUIRED, cooling_rule, doubtful_pair, pair_checks
from recommendation.performance import GAMING, USE_WEIGHTS, cpu_game, gpu_points, has_graphics
from recommendation.power import RESERVE_W, cpu_watts, gpu_watts, recommended_psu
from . import CASES, load, save

STEPS, SEEDS, DRAWS = 20_000, 10, 5_000


def forbidden(choices: dict) -> set[tuple[int, int]]:
    bad = set()
    for left,right in dict.fromkeys((*PAIRS,("cpu","cooler"),("cpu","gpu"))):
        for a in choices.get(left,()):
            for b in choices.get(right,()):
                rules = pair_checks(left,a["specs"],right,b["specs"],1,gpu_watts(a) if left=="gpu" else None)
                if (any(rule["status"]=="incompatible" for rule in rules)
                        or (left,right)==("cpu","mainboard") and doubtful_pair(a,b)
                        or (left,right)==("cpu","cooler") and any(rule["status"]!="compatible" for rule in (*rules,cooling_rule(a,b)))
                        or (left,right)==("gpu","psu") and recommended_psu(a)>b["specs"]["wattage"]
                        or (left,right)==("cpu","gpu") and b is service.NO_CARD and not has_graphics(a)):
                    bad.add((a["id"],b["id"]))
    return bad


def valid(build: dict, budget: int, bad: set, use: str) -> bool:
    """Kiểm tra được cả cấu hình mới chọn một phần."""
    items = list(build.values())
    if sum(item["min_price"] for item in items)>budget or any((a["id"],b["id"]) in bad for a in items for b in items):
        return False
    if {"cpu","gpu"}<=build.keys():
        if "psu" in build and 1.2*load(build)+RESERVE_W>build["psu"]["specs"]["wattage"]:
            return False
        if use in GAMING and round(cpu_game(build["cpu"]))<60+round(0.4*gpu_points(build["gpu"])):
            return False
    return True


def points(build: dict) -> int:
    return sum(item["performance"] for item in build.values())


def optimal(choices: dict, budget: int, bad: set, use: str) -> tuple[str, float, float]:
    model = cp_model.CpModel()
    group = {key:[(item,model.NewBoolVar(str(item["id"]))) for item in choices[key]] for key in REQUIRED}
    flat = [pair for pairs in group.values() for pair in pairs]
    chosen = {item["id"]:var for item,var in flat}
    for pairs in group.values():
        model.AddExactlyOne(var for _,var in pairs)
    model.Add(sum(item["min_price"]*var for item,var in flat)<=budget)
    for a,b in bad:
        model.AddBoolOr([chosen[a].Not(),chosen[b].Not()])
    model.Add(12*sum(cpu_watts(item)*var for item,var in group["cpu"])+12*sum((gpu_watts(item) or 0)*var for item,var in group["gpu"])+10*RESERVE_W
              <=sum(10*item["specs"]["wattage"]*var for item,var in group["psu"]))
    if use in GAMING:
        model.Add(sum(round(cpu_game(item))*var for item,var in group["cpu"])>=60+sum(round(0.4*gpu_points(item))*var for item,var in group["gpu"]))
    model.Maximize(sum(item["performance"]*var for item,var in flat))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds, solver.parameters.num_search_workers = 10, 1
    start = time.perf_counter()
    status = solver.Solve(model)
    return solver.StatusName(status),solver.ObjectiveValue(),time.perf_counter()-start


def greedy(choices: dict, budget: int, bad: set, use: str) -> int | None:
    _,cpu_weight,gpu_weight,_ = USE_WEIGHTS[use]
    order = (["gpu","cpu"] if gpu_weight>=cpu_weight else ["cpu","gpu"])+["mainboard","ram","ssd","psu","case","cooler"]
    ranked = {key:sorted(choices[key],key=lambda item:(-item["performance"],item["min_price"])) for key in order}
    cheapest = {key:min(item["min_price"] for item in choices[key]) for key in order}
    steps = 0

    def pick(position: int, build: dict) -> dict | None:
        nonlocal steps
        if position==len(order):
            return build
        reserve = sum(cheapest[key] for key in order[position+1:])
        for item in ranked[order[position]]:
            steps += 1
            if steps>STEPS:
                return None
            trial = {**build,order[position]:item}
            if valid(trial,budget-reserve,bad,use) and (found:=pick(position+1,trial)):
                return found
        return None

    build = pick(0,{})
    return points(build) if build else None


def randomly(choices: dict, budget: int, bad: set, use: str) -> list[int]:
    best = []
    for seed in range(SEEDS):
        generator, top = random.Random(seed), 0
        for _ in range(DRAWS):
            build = {key:generator.choice(choices[key]) for key in REQUIRED}
            if valid(build,budget,bad,use):
                top = max(top,points(build))
        best.append(top)
    return best


def compare(millions: int, use: str) -> dict:
    budget = millions*10**6
    with SessionLocal() as db:
        choices = service.options(db,service.RecommendRequest(budget=budget,use_case=use))
    bad = forbidden(choices)
    status,best,seconds = optimal(choices,budget,bad,use)
    simple, draws = greedy(choices,budget,bad,use), randomly(choices,budget,bad,use)
    gap = lambda value:None if value is None else round(100*(value/best-1),2)
    return {"budget":millions,"use":use,"status":status,"cpsat":best,"cpsat_seconds":round(seconds,2),"greedy":simple,"greedy_gap_pct":gap(simple),
            "random_mean":sum(draws)/SEEDS,"random_gap_pct":gap(sum(draws)/SEEDS),"random_worst_gap_pct":gap(min(draws))}


def main() -> None:
    with Pool(5) as pool:
        rows = pool.starmap(compare,CASES,chunksize=1)
    found = [row["greedy_gap_pct"] for row in rows if row["greedy"] is not None]
    save("solver",{"optimal":f"{sum(row['status']=='OPTIMAL' for row in rows)}/{len(rows)}",
                   "cpsat_seconds":[min(row["cpsat_seconds"] for row in rows),max(row["cpsat_seconds"] for row in rows)],
                   "greedy":{"found":f"{len(found)}/{len(rows)}","equal":sum(gap==0 for gap in found),"mean_gap_pct":round(sum(found)/len(found),2),"worst_gap_pct":min(found)},
                   "random":{"mean_gap_pct":round(sum(row["random_gap_pct"] for row in rows)/len(rows),2),"worst_gap_pct":min(row["random_worst_gap_pct"] for row in rows)},
                   "requests":rows},hide="requests")


if __name__=="__main__":
    main()
