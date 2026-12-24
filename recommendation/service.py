"""Tính giá cấu hình và tối ưu các lựa chọn bằng CP-SAT."""
from collections import defaultdict
import re
from statistics import median
from typing import Literal

from fastapi import HTTPException
from ortools.sat.python import cp_model
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.catalog import details, serialize
from backend.app.models import Component, ComponentSpec, Offer
from backend.app.source_rights import reference_only_products
from pipeline.normalization import excluded_product, fold, title_category
from .compatibility import PAIRS, REQUIRED, cooling_rule, doubtful_pair, evaluate, evidence, pair_checks
from .performance import GAMING, cpu_game, gpu_points, performance
from .power import RESERVE_W, cpu_watts, gpu_chip, gpu_watts

USES = ("Văn phòng","Học tập","Lập trình","Gaming eSports","Gaming AAA","Thiết kế đồ họa",
        "Dựng phim","Render 3D","AI và Machine Learning","Streaming","Workstation")
# Mỗi thông số cần cho quy tắc tương thích đáng 3 triệu đồng. Trên 60 cấu hình thử, điểm hiệu năng giảm trung bình 0,9%,
# nhiều nhất 4,5%, nhỏ hơn sai số của bảng tham chiếu, còn số cấu hình được xác nhận đủ tăng từ 7 lên 39.
EVIDENCE_W = 3000
SOLVE_SECONDS = 1.5


class Choice(BaseModel):
    component_id: int = Field(gt=0)
    quantity: int = Field(default=1,ge=1,le=8)
    offer_id: int | None = Field(default=None,gt=0)
    owned: bool = False

    @model_validator(mode="after")
    def owned_without_offer(self):
        if self.owned and self.offer_id:
            raise ValueError("Linh kiện đã sở hữu không cần chọn nơi mua.")
        return self


class BuildRequest(BaseModel):
    items: list[Choice] = Field(max_length=12)
    budget: int | None = Field(default=None,ge=0,le=2_000_000_000)

    @field_validator("items")
    @classmethod
    def unique_components(cls, items):
        if len(items)!=len({i.component_id for i in items}):
            raise ValueError("Mỗi linh kiện chỉ xuất hiện một lần.")
        return items


class RecommendRequest(BaseModel):
    budget: int = Field(ge=1_000_000,le=2_000_000_000)
    use_case: str = Field(default="Gaming AAA",max_length=60)
    brand: str = Field(default="",max_length=80)
    require_wifi: bool = False
    require_bluetooth: bool = False
    resolution: Literal["","1080p","1440p","4K"] = ""
    case_size: Literal["","sff","mini","mid","full"] = ""
    prefer_low_power: bool = False
    minimum_ram_gb: int = Field(default=8,ge=0,le=256)
    minimum_vram_gb: int = Field(default=0,ge=0,le=48)
    owned_items: list[Choice] = Field(default_factory=list,max_length=10)

    @field_validator("use_case")
    @classmethod
    def known_use_case(cls, value):
        if value not in USES:
            raise ValueError("Nhu cầu sử dụng không hợp lệ.")
        return value


def pricing(session: Session, request: BuildRequest, reopen: bool = False) -> dict:
    """reopen: mở lại cấu hình đã có, chấp nhận linh kiện đã ẩn và nơi bán không còn hàng."""
    items = []
    for choice in request.items:
        component = details(session,choice.component_id,reopen)
        if choice.quantity > 1 and component["category"] not in {"ram","ssd","hdd"}:
            raise HTTPException(422,"Nhóm linh kiện này chỉ hỗ trợ số lượng 1.")
        offers = component["offers"] if component["active"] else []
        if choice.owned:
            items.append({**component,"quantity":choice.quantity,"offer":None,"price":0,"owned":True})
            continue
        offer = next((o for o in offers if o["id"] == choice.offer_id),None)
        if choice.offer_id and not reopen:
            if offer is None:
                raise HTTPException(422,"Nhà bán lẻ đã chọn không bán linh kiện này.")
            if offer["stock"]=="out":
                raise HTTPException(422,"Linh kiện đã hết hàng tại nhà bán lẻ đã chọn.")
        if offer is None or offer["stock"]=="out":
            offer = next((o for o in offers if o["stock"]!="out" and o["price"] is not None),None)
        items.append({**component,"quantity":choice.quantity,"offer":offer,"price":offer["price"] if offer else None,"owned":False})
    return evaluate(items,request.budget)


def suitable(item: dict) -> bool:
    """Lọc phụ kiện, bộ máy hoàn chỉnh và hàng đã dùng khỏi đề xuất mua."""
    title = fold(item["name"])
    if excluded_product(item["name"]) or re.search(r"\b(?:demo|da su dung|hang trung bay|cu dep|2nd hand|second hand)\b",title):
        return False
    category, specs = item["category"], item["specs"]
    named = title_category(item["name"])
    if named is not None and named != category:
        return False
    if category == "cpu":
        return bool(re.search(r"\b(ryzen|xeon|core|celeron|athlon|pentium|sempron|threadripper)\b",title))
    if category == "ram" and re.search(r"\b(?:ecc|server|registered|rdimm)\b",title):
        return False  # RAM máy chủ không dùng được trên bo mạch máy bàn thông thường.
    if category == "gpu":
        return bool(2<=specs.get("vram_gb",0)<=192 and re.search(r"\b(?:rtx|gtx|radeon|arc|rx|quadro|geforce|firepro)(?=\b|\d)",title))
    if category == "ssd":
        # Ổ mSATA cần khe riêng, bo mạch máy bàn trong danh mục không có.
        return bool(specs.get("capacity_gb",0)>=120 and re.search(r"\b(ssd|nvme)\b",title) and "msata" not in title)
    if category == "case":
        return named=="case" or bool(specs.get("supported_form_factors"))
    if category == "cooler":
        return named=="cooler" or bool(specs.get("sockets"))
    return True


def gpu_price_floors(session: Session) -> dict[str, float]:
    """Giá dưới 40% trung vị cùng chip bị coi là sai lệch và không dùng để đề xuất."""
    prices = defaultdict(list)
    for name,amount in session.execute(select(Component.name,Offer.price).join(Offer,Offer.component_id==Component.id).where(
            Component.active.is_(True),Component.category=="gpu",Offer.price.is_not(None))):
        chip = gpu_chip(name)
        if chip:
            prices[chip].append(amount)
    return {chip:0.4*median(values) for chip,values in prices.items()}


def frontier(items: list[dict]) -> list[dict]:
    """Các mẫu không bị mẫu khác rẻ hơn mà hiệu năng bằng hoặc cao hơn lấn át."""
    best, result = -1, []
    for item in sorted(items,key=lambda x:(x["min_price"],-x["performance"],x["id"])):
        if item["performance"] > best:
            best = item["performance"]
            result.append(item)
    return result


def options(session: Session, request: RecommendRequest, exclude_reference_only:bool=False) -> dict[str, list[dict]]:
    workload_floor={"Gaming AAA":(4,4,240),"AI và Machine Learning":(4,6,240),"Render 3D":(4,4,240),
                    "Dựng phim":(4,4,240),"Streaming":(4,4,240)}
    cpu_min,gpu_min,disk_min=workload_floor.get(request.use_case,(0,2,120))
    ram_min=8 if request.use_case in {"Văn phòng","Học tập","Lập trình","Gaming eSports"} else 16
    if request.use_case in {"Gaming AAA","Gaming eSports","Render 3D","Dựng phim"}:
        gpu_min=max(gpu_min,{"1440p":8,"4K":12}.get(request.resolution,0))
    price = select(Offer.component_id,func.min(Offer.price).label("amount")).where(
        Offer.price.is_not(None), Offer.stock!="out",Offer.price<=request.budget
    ).group_by(Offer.component_id).subquery()
    query = select(Component,ComponentSpec,price.c.amount).join(price,price.c.component_id==Component.id).join(
        ComponentSpec,ComponentSpec.component_id==Component.id).where(Component.active.is_(True),Component.category.in_(REQUIRED))
    if exclude_reference_only:
        query=query.where(~Component.id.in_(reference_only_products()))
    floors = gpu_price_floors(session)
    grouped = defaultdict(list)
    for component,spec,amount in session.execute(query):
        item = serialize(component,spec,amount)
        if not suitable(item):
            continue
        s = item["specs"]
        if component.category in {"cpu","mainboard"} and not s.get("socket"):
            continue
        if component.category == "cpu" and s.get("cores",0)<cpu_min:
            continue
        if component.category in {"mainboard","ram"} and not s.get("ddr"):
            continue
        if component.category == "mainboard" and request.require_wifi and not s.get("wifi"):
            continue
        if component.category == "mainboard" and request.require_bluetooth and not s.get("bluetooth"):
            continue
        if component.category == "case" and request.case_size and s.get("case_size")!=request.case_size:
            continue
        if component.category == "ram" and (s.get("form_factor") == "SODIMM" or s.get("capacity_gb",0)<max(ram_min,request.minimum_ram_gb)):
            continue
        if component.category == "gpu" and s.get("vram_gb",0)<max(gpu_min,request.minimum_vram_gb):
            continue
        if component.category == "gpu" and (gpu_watts(item) is None or amount<floors.get(gpu_chip(item["name"]),0)):
            continue
        if component.category == "ssd" and s.get("capacity_gb",0)<disk_min:
            continue
        if component.category == "cooler" and not s.get("sockets"):
            continue
        if component.category == "psu" and not s.get("wattage"):
            continue
        item["performance"] = performance(item,request.use_case)
        grouped[component.category].append(item)

    selected = {}
    for category,candidates in grouped.items():
        variants = defaultdict(list)
        for item in sorted(candidates,key=lambda x:(x["min_price"],x["id"])):
            spec = item["specs"]
            variant = (spec.get("socket"),spec.get("ddr")) if category in {"cpu","mainboard","ram"} else (spec.get("wattage"),) if category=="psu" else (category,)
            variants[variant].append(item)
        take = {}
        for group in variants.values():
            width = 6 if category in {"cpu","mainboard"} else 3 if category=="psu" else 12
            ranked = sorted(group,key=lambda x:(-x["performance"],-len(x["specs"]),x["min_price"],x["id"]))
            rich = sorted(group,key=lambda x:(-len(x["specs"]),x["min_price"],x["id"]))
            known = sorted(group,key=lambda x:(-evidence(x),x["min_price"],x["id"]))
            preferred = [x for x in group if request.brand and (x["brand"] or "").casefold()==request.brand.casefold()]
            for item in group[:width]+frontier(group)+ranked[:width]+rich[:width]+known[:width]+preferred[:width]:
                take[item["id"]] = item
        selected[category] = list(take.values())
    return selected


def recommendations(session: Session, request: RecommendRequest, exclude_reference_only:bool=False) -> dict:
    candidates = options(session,request,exclude_reference_only)
    owned_choices=[Choice(component_id=item.component_id,quantity=item.quantity,owned=True) for item in request.owned_items]
    owned_parts=pricing(session,BuildRequest(items=owned_choices))["items"]
    if exclude_reference_only and owned_parts:
        from backend.app.source_rights import reference_only
        if any(reference_only(session,item["id"]) for item in owned_parts):
            return {"builds":[],"message":"Một linh kiện đã sở hữu thuộc nguồn chỉ dùng để tham chiếu."}
    owned={item["category"]:item for item in owned_parts}
    if len(owned)!=len(owned_parts):
        raise HTTPException(422,"Chỉ chọn một mẫu đã sở hữu cho mỗi nhóm.")
    required=(*REQUIRED,"hdd") if "hdd" in owned else REQUIRED
    extras=[item for item in owned_choices if all(item.component_id!=owned[key]["id"] for key in required if key in owned)]
    choices_by_id={item.component_id:item for item in owned_choices}
    for key,item in owned.items():
        candidates[key]=[{**item,"min_price":0,"performance":performance(item,request.use_case)}]
    if any(not candidates.get(key) for key in required):
        return {"builds":[],"message":"Danh mục chưa có đủ linh kiện đáp ứng lựa chọn. Hãy thử nới yêu cầu."}
    model = cp_model.CpModel()
    pairs = {key:[(item, model.NewBoolVar(str(item["id"]))) for item in candidates[key]] for key in required}
    flat = [value for group in pairs.values() for value in group]
    for group in pairs.values():
        model.AddExactlyOne(var for _,var in group)
    price = sum(item["min_price"]*var for item,var in flat)
    model.Add(price <= request.budget)
    for left,right in PAIRS:
        if left not in pairs or right not in pairs:
            continue
        for a,av in pairs[left]:
            for b,bv in pairs[right]:
                if any(rule["status"]=="incompatible" for rule in pair_checks(left,a["specs"],right,b["specs"],b.get("quantity",1),
                                                                              gpu_watts(a) if left=="gpu" else None)):
                    model.AddBoolOr([av.Not(),bv.Not()])
                elif left=="cpu" and right=="mainboard" and not (a["id"] in choices_by_id and b["id"] in choices_by_id) and doubtful_pair(a,b):
                    model.AddBoolOr([av.Not(),bv.Not()])
    if "cooler" not in owned:
        for cpu,cpu_var in pairs["cpu"]:
            for cooler,cooler_var in pairs["cooler"]:
                if cooling_rule(cpu,cooler)["status"]!="compatible":
                    model.AddBoolOr([cpu_var.Not(),cooler_var.Not()])
    # GPU đã sở hữu có thể không rõ công suất. Khi đó dùng mức 300 W.
    watts = {item["id"]:cpu_watts(item) if kind=="cpu" else gpu_watts(item) or 300
             for kind in ("cpu","gpu") for item,_ in pairs[kind]}
    power = sum(watts[item["id"]]*var for kind in ("cpu","gpu") for item,var in pairs[kind])
    # Bộ nguồn mới dư 20% cho CPU và GPU. Đây là mức dư khi thiết kế, không phải số của hãng. Nguồn đã sở hữu chỉ cần đủ.
    margin = 10 if "psu" in owned else 12
    if all(item["specs"].get("wattage") for item,_ in pairs["psu"]):
        model.Add(
            margin*power + 10*RESERVE_W
            <= sum(10*item["specs"]["wattage"]*var for item,var in pairs["psu"])
        )
    # Chơi game: CPU phải đủ mạnh so với GPU để tránh nghẽn (ngưỡng ước lượng).
    if request.use_case in GAMING and "cpu" not in owned and "gpu" not in owned:
        model.Add(sum(round(cpu_game(item))*var for item,var in pairs["cpu"])
                  >= 60 + sum(round(0.4*gpu_points(item))*var for item,var in pairs["gpu"]))
    # Mỗi thông số đã biết đáng 300 nghìn đồng, đúng thương hiệu ưu tiên đáng 3 triệu đồng mỗi linh kiện.
    # Thông số cần cho quy tắc tương thích đáng thêm EVIDENCE_W nghìn đồng.
    quality = sum((len(item["specs"])*300 + evidence(item)*EVIDENCE_W + (3000 if request.brand and (item["brand"] or "").casefold()==request.brand.casefold() else 0))*var for item,var in flat)
    score = sum(item["performance"]*var for item,var in flat)
    units = sum((item["min_price"]//1000)*var for item,var in flat)
    power_preference = 500*power if request.prefer_low_power else 0  # 100 W bằng 50 điểm hiệu năng
    builds = []
    for title,share in (("Tối ưu chi phí",0.6),("Cân bằng",0.8),("Ưu tiên hiệu năng",1.0)):
        # Hiệu năng cao nhất trong một phần ngân sách. Nếu phần đó không đủ thì lấy cấu hình rẻ nhất.
        cap = model.NewBoolVar(title)
        model.Add(price <= int(share*request.budget)).OnlyEnforceIf(cap)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = SOLVE_SECONDS
        solver.parameters.num_search_workers = 1
        model.ClearAssumptions()
        model.AddAssumptions([cap])
        model.Maximize(score*1000+quality-units-power_preference)
        status = solver.Solve(model)
        model.ClearAssumptions()
        cheapest = status not in (cp_model.FEASIBLE,cp_model.OPTIMAL)
        if cheapest:
            model.Maximize(-price)  # câu giải thích nói "rẻ nhất", nên không trộn thêm công suất
            status = solver.Solve(model)
        if status not in (cp_model.FEASIBLE,cp_model.OPTIMAL):
            continue
        selections = [(item,var) for item,var in flat if solver.Value(var)]
        purchasable=sum(item["id"] not in choices_by_id for item,_ in selections)
        model.Add(sum(var for _,var in selections) <= len(selections)-max(1,min(2,purchasable)))
        selected=[choices_by_id.get(item["id"]) or Choice(component_id=item["id"]) for item,_ in selections]
        result = pricing(session,BuildRequest(items=[*selected,*extras],budget=request.budget))
        if result["status"]=="incompatible" or not result["known_total"] or result["remaining"]<0:
            continue
        points = sum(item["performance"] for item,_ in selections)
        if cheapest:
            explanation = "Cấu hình rẻ nhất đáp ứng yêu cầu" if not builds else "Cấu hình rẻ nhất trong các phương án còn lại"
            explanation += f"; ngân sách chưa đủ để giữ ở mức {share:.0%}." if result["total"]>share*request.budget else "."
        elif builds and points<=max(build["score"] for build in builds):
            explanation = "Phương án linh kiện khác; điểm hiệu năng không cao hơn phương án trước."
        else:
            explanation = {"Tối ưu chi phí":"Ưu tiên hiệu năng và linh kiện có thông số rõ ràng trong khoảng 60% ngân sách, phần còn lại để dành nâng cấp.",
                           "Cân bằng":"Ưu tiên hiệu năng và linh kiện có thông số rõ ràng trong khoảng 80% ngân sách.",
                           "Ưu tiên hiệu năng":"Ưu tiên hiệu năng và linh kiện có thông số rõ ràng trong toàn bộ ngân sách."}[title]
        builds.append({"title":title,"score":points,
                       "score_label":"Điểm ước lượng theo bảng hiệu năng tham chiếu của CPU, GPU, dung lượng RAM và ổ lưu trữ",
                       "explanation":explanation,**result})
    return {"builds":builds,"message":None if builds else "Không tìm thấy cấu hình trong ngân sách và các ràng buộc hiện tại."}
