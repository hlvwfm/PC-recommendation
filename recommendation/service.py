"""Tính giá cấu hình và tối ưu các lựa chọn bằng CP-SAT."""
from collections import defaultdict
import re
from statistics import median
from typing import Literal

from fastapi import HTTPException
from ortools.sat.python import cp_model
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.catalog import details, serialize
from backend.app.models import Component, ComponentSpec, Offer
from backend.app.source_rights import reference_only_products, whole_pc_only
from pipeline.normalization import excluded_product, fold, title_category
from .compatibility import PAIRS, REQUIRED, cooling_rule, doubtful_pair, evaluate, evidence, pair_checks
from .performance import GAMING, cpu_game, gpu_points, has_graphics, performance
from .power import RESERVE_W, cpu_watts, gpu_chip, gpu_watts, recommended_psu

USES = ("Văn phòng","Học tập","Lập trình","Gaming eSports","Gaming AAA","Thiết kế đồ họa",
        "Dựng phim","Render 3D","AI và Machine Learning","Streaming","Workstation")
# Mỗi thông số cần cho quy tắc tương thích đáng 3 triệu đồng. Trên 60 cấu hình thử, điểm hiệu năng giảm trung bình khoảng 1%,
# còn số cấu hình được xác nhận đủ tăng từ 9 lên 40 (reports/evaluation/ablation.json).
EVIDENCE_W = 3000
SOLVE_SECONDS = 1.5
# Nhu cầu chạy được bằng đồ họa tích hợp, nên bộ tối ưu được chọn không mua card rời.
CARD_OPTIONAL = {"Văn phòng","Học tập","Lập trình"}
NO_CARD = {"id":0,"name":"","category":"gpu","brand":None,"specs":{},"min_price":0,"performance":0,"shop":None,"offer_id":None}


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
    max_shops: Literal[2,3] | None = None
    in_stock_only: bool = False
    owned_items: list[Choice] = Field(default_factory=list,max_length=10)

    @field_validator("use_case")
    @classmethod
    def known_use_case(cls, value):
        if value not in USES:
            raise ValueError("Nhu cầu sử dụng không hợp lệ.")
        return value


class ReplaceRequest(BaseModel):
    request: RecommendRequest
    build: BuildRequest
    category: str = Field(max_length=20)
    skip: list[int] = Field(default_factory=list,max_length=100)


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
            usable = [o for o in offers if o["stock"]!="out" and o["price"] is not None]
            # Ưu tiên giá mua lẻ được. Giá chỉ dành cho cả bộ PC chỉ dùng khi không còn nơi nào khác.
            offer = next((o for o in usable if not o["whole_pc_only"]),usable[0] if usable else None)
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


def purchasable(session: Session, request: RecommendRequest, exclude_reference_only:bool=False) -> dict[str, list[dict]]:
    """Linh kiện đáp ứng yêu cầu, mỗi linh kiện ở nơi bán rẻ nhất. Khi giới hạn số cửa hàng thì tính riêng từng cửa hàng."""
    workload_floor={"Gaming AAA":(4,4,240),"AI và Machine Learning":(4,6,240),"Render 3D":(4,4,240),
                    "Dựng phim":(4,4,240),"Streaming":(4,4,240)}
    cpu_min,gpu_min,disk_min=workload_floor.get(request.use_case,(0,2,120))
    ram_min=8 if request.use_case in {"Văn phòng","Học tập","Lập trình","Gaming eSports"} else 16
    if request.use_case in {"Gaming AAA","Gaming eSports","Render 3D","Dựng phim"}:
        gpu_min=max(gpu_min,{"1440p":8,"4K":12}.get(request.resolution,0))
    query = select(Component,ComponentSpec,Offer).join(Offer,Offer.component_id==Component.id).join(
        ComponentSpec,ComponentSpec.component_id==Component.id).where(Component.active.is_(True),Component.category.in_(REQUIRED),
        Offer.price.is_not(None),Offer.stock!="out",Offer.price<=request.budget,~whole_pc_only()).order_by(Offer.price,Offer.id)
    if request.in_stock_only:
        query=query.where(Offer.stock=="in")
    if exclude_reference_only:
        query=query.where(~Component.id.in_(reference_only_products()))
    floors = gpu_price_floors(session)
    grouped, seen = defaultdict(list), set()
    for component,spec,offer in session.execute(query):
        amount, shop = offer.price, offer.retailer if request.max_shops else None
        if (component.id,shop) in seen:
            continue
        seen.add((component.id,shop))
        item = {**serialize(component,spec,amount),"shop":shop,"offer_id":offer.id}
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
    return grouped


def options(session: Session, request: RecommendRequest, exclude_reference_only:bool=False) -> dict[str, list[dict]]:
    """Rút gọn linh kiện mua được của mỗi nhóm thành ứng viên cho bộ tối ưu."""
    card_optional = request.use_case in CARD_OPTIONAL and not request.minimum_vram_gb
    grouped = purchasable(session,request,exclude_reference_only)
    selected = {}
    for category,candidates in grouped.items():
        variants = defaultdict(list)
        for item in sorted(candidates,key=lambda x:(x["min_price"],x["id"])):
            spec = item["specs"]
            variant = (spec.get("socket"),spec.get("ddr")) if category in {"cpu","mainboard","ram"} else (spec.get("wattage"),) if category=="psu" else (category,)
            if category=="cpu" and card_optional:
                variant += (has_graphics(item),)
            variants[(*variant,item["shop"])].append(item)
        take = {}
        for group in variants.values():
            width = 6 if category in {"cpu","mainboard"} else 3 if category=="psu" else 12
            ranked = sorted(group,key=lambda x:(-x["performance"],-len(x["specs"]),x["min_price"],x["id"]))
            rich = sorted(group,key=lambda x:(-len(x["specs"]),x["min_price"],x["id"]))
            known = sorted(group,key=lambda x:(-evidence(x),x["min_price"],x["id"]))
            preferred = [x for x in group if request.brand and (x["brand"] or "").casefold()==request.brand.casefold()]
            for item in group[:width]+frontier(group)+ranked[:width]+rich[:width]+known[:width]+preferred[:width]:
                take[item["offer_id"]] = item
        selected[category] = list(take.values())
    if card_optional:
        selected["gpu"] = [*selected.get("gpu",[]),NO_CARD]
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
        candidates[key]=[{**item,"min_price":0,"performance":performance(item,request.use_case),"shop":None,"offer_id":None}]
    if any(not candidates.get(key) for key in required):
        return {"builds":[],"message":"Danh mục chưa có đủ linh kiện đáp ứng lựa chọn. Hãy thử nới yêu cầu."}
    model = cp_model.CpModel()
    pairs = {key:[(item, model.NewBoolVar(str(item["offer_id"]))) for item in candidates[key]] for key in required}
    flat = [value for group in pairs.values() for value in group]
    for group in pairs.values():
        model.AddExactlyOne(var for _,var in group)
    price = sum(item["min_price"]*var for item,var in flat)
    model.Add(price <= request.budget)
    if request.max_shops:
        used = {shop:model.NewBoolVar(shop) for shop in {item["shop"] for item,_ in flat} if shop}
        for group in pairs.values():
            for shop,var in used.items():
                model.Add(sum(v for item,v in group if item["shop"]==shop) <= var)
        model.Add(sum(used.values()) <= request.max_shops)
    for card,card_var in pairs["gpu"]:
        if card is NO_CARD:
            model.Add(sum(var for item,var in pairs["cpu"] if has_graphics(item)) >= card_var)
    # Mỗi nhóm chọn đúng một món, nên mọi món không hợp với a gộp được vào một ràng buộc.
    for left,right in PAIRS:
        if left not in pairs or right not in pairs:
            continue
        for a,av in pairs[left]:
            watts_a = gpu_watts(a) if left=="gpu" else None
            model.AddAtMostOne([av,*(bv for b,bv in pairs[right]
                if any(rule["status"]=="incompatible" for rule in pair_checks(left,a["specs"],right,b["specs"],b.get("quantity",1),watts_a))
                or left=="cpu" and right=="mainboard" and not (a["id"] in choices_by_id and b["id"] in choices_by_id) and doubtful_pair(a,b))])
    if "cooler" not in owned:
        for cpu,cpu_var in pairs["cpu"]:
            model.AddAtMostOne([cpu_var,*(var for cooler,var in pairs["cooler"] if cooling_rule(cpu,cooler)["status"]!="compatible"
                or any(rule["status"]!="compatible" for rule in pair_checks("cpu",cpu["specs"],"cooler",cooler["specs"])))])
    # GPU đã sở hữu có thể không rõ công suất. Khi đó dùng mức 300 W.
    watts = {item["id"]:0 if item is NO_CARD else cpu_watts(item) if kind=="cpu" else gpu_watts(item) or 300
             for kind in ("cpu","gpu") for item,_ in pairs[kind]}
    power = sum(watts[item["id"]]*var for kind in ("cpu","gpu") for item,var in pairs[kind])
    # Bộ nguồn mới dư 20% cho CPU và GPU. Đây là mức dư khi thiết kế, không phải số của hãng. Nguồn đã sở hữu chỉ cần đủ.
    margin = 10 if "psu" in owned else 12
    if all(item["specs"].get("wattage") for item,_ in pairs["psu"]):
        model.Add(
            margin*power + 10*RESERVE_W
            <= sum(10*item["specs"]["wattage"]*var for item,var in pairs["psu"])
        )
    if "psu" not in owned:
        for psu,psu_var in pairs["psu"]:
            model.AddAtMostOne([psu_var,*(var for card,var in pairs["gpu"] if recommended_psu(card)>psu["specs"]["wattage"])])
    # Chơi game: CPU phải đủ mạnh so với GPU để tránh nghẽn (ngưỡng ước lượng).
    if request.use_case in GAMING and "cpu" not in owned and "gpu" not in owned:
        model.Add(sum(round(cpu_game(item))*var for item,var in pairs["cpu"])
                  >= 60 + sum(round(0.4*gpu_points(item))*var for item,var in pairs["gpu"]))
    # Mỗi thông số đã biết đáng 300 nghìn đồng, đúng thương hiệu ưu tiên đáng 3 triệu đồng mỗi linh kiện.
    # Thông số cần cho quy tắc tương thích đáng thêm EVIDENCE_W nghìn đồng.
    # Không mua card thì không có gì chưa rõ, nên lựa chọn đó được cộng bằng card có thông số đầy đủ nhất.
    def known(item: dict) -> int:
        if item is NO_CARD:
            return max((known(card) for card,_ in pairs["gpu"] if card is not NO_CARD),default=0)
        return len(item["specs"])*300 + evidence(item)*EVIDENCE_W + (3000 if request.brand and (item["brand"] or "").casefold()==request.brand.casefold() else 0)
    quality = sum(known(item)*var for item,var in flat)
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
        solver.parameters.cp_model_probing_level = 0  # nhanh hơn khoảng một phần ba, kết quả như cũ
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
        selections = [item for item,var in flat if solver.Value(var)]
        chosen = {item["id"] for item in selections}
        purchasable=sum(item["id"] not in choices_by_id for item in selections)
        model.Add(sum(var for item,var in flat if item["id"] in chosen) <= len(selections)-max(1,min(2,purchasable)))
        selected=[choices_by_id.get(item["id"]) or Choice(component_id=item["id"],offer_id=item["offer_id"]) for item in selections if item is not NO_CARD]
        result = pricing(session,BuildRequest(items=[*selected,*extras],budget=request.budget))
        if result["status"]=="incompatible" or not result["known_total"] or result["remaining"]<0:
            continue
        points = sum(item["performance"] for item in selections)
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


def replacements(session: Session, body: ReplaceRequest) -> dict:
    """Ba món thay thế gần giống nhất cho một linh kiện đã hết hàng, theo đúng các ràng buộc của bộ tối ưu và giữ nguyên các món khác."""
    request, before = body.request, pricing(session,body.build,reopen=True)
    old = next((item for item in before["items"] if item["category"]==body.category and not item["owned"]),None)
    if old is None or old["category"] not in REQUIRED or not before["known_total"]:
        raise HTTPException(422,"Không thể tìm món thay thế cho nhóm này.")
    kept = [item for item in before["items"] if item is not old]
    owned = {item["category"] for item in kept if item["owned"]}
    shops = {item["offer"]["retailer"] for item in kept if item["offer"]}
    spent = sum(item["price"]*item["quantity"] for item in kept)
    unclear = lambda report: sum(rule["status"]=="unknown" for rule in report["checks"])
    ranked = []
    for item in purchasable(session,request)[body.category]:
        if (item["id"]==old["id"] or item["id"] in body.skip or spent+item["min_price"]*old["quantity"]>request.budget
                or request.max_shops and len(shops|{item["shop"]})>request.max_shops):
            continue
        report = evaluate([*kept,{**item,"quantity":old["quantity"],"price":item["min_price"]}],None)
        parts, checks = {x["category"]:x for x in report["items"]}, {rule["key"]:rule["status"] for rule in report["checks"]}
        cpu, gpu, psu = parts.get("cpu"), parts.get("gpu"), parts.get("psu")
        if (report["status"]=="incompatible" or not set(report["missing"])<=set(before["missing"])
                or body.category in {"cpu","mainboard"} and cpu and "mainboard" in parts and doubtful_pair(cpu,parts["mainboard"])
                or "cooler" not in owned and any(checks.get(key,"compatible")!="compatible" for key in ("cooler_socket","cooling"))
                or "psu" not in owned and checks.get("psu_recommended")=="warning"
                or "psu" not in owned and cpu and psu and 1.2*(cpu_watts(cpu)+(gpu_watts(gpu) or 300 if gpu else 0))+RESERVE_W>psu["specs"]["wattage"]
                or request.use_case in GAMING and cpu and gpu and not owned&{"cpu","gpu"} and round(cpu_game(cpu))<60+round(0.4*gpu_points(gpu))):
            continue
        change = item["performance"]-performance(old,request.use_case)
        ranked.append((max(0,unclear(report)-unclear(before)),abs(change),abs(item["min_price"]-old["price"]),item["min_price"],item["id"],change,item["offer_id"]))
    choices = {}
    for *_,id_,change,offer_id in sorted(ranked):
        if id_ in choices:
            continue
        items = [Choice(component_id=id_,quantity=old["quantity"],offer_id=offer_id) if x is old
                 else Choice(component_id=x["id"],quantity=x["quantity"],offer_id=x["offer"] and x["offer"]["id"],owned=x["owned"]) for x in before["items"]]
        choices[id_] = {"id":id_,"score_change":change,"after":pricing(session,BuildRequest(items=items,budget=request.budget))}
        if len(choices)==3:
            break
    return {"choices":list(choices.values()),"message":None if choices else "Không có món khác vừa với cấu hình và ngân sách. Hãy tăng ngân sách rồi tạo lại gợi ý."}
