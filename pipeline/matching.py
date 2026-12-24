"""Tạo khóa để tự động gộp sản phẩm trùng. Trường hợp không chắc chắn thì đề xuất cho quản trị viên."""
import re
from collections import defaultdict
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert

from backend.app.models import Component, ComponentSpec, MatchCandidate, Offer
from .normalization import fold, title_category


IDENTITY_FIELDS=("capacity_gb","vram_gb","socket","ddr","wattage","interface","form_factor")


def identity_conflicts(left:dict,right:dict) -> bool:
    return any(key in left and key in right and left[key]!=right[key] for key in IDENTITY_FIELDS)


CPU_MODEL=re.compile(r"\b(?:i[3579][ -]*(\d{4,5}[a-z]{0,2})|ultra [3579][ -]*(\d{3}[a-z]{0,2})|ryzen (?:threadripper )?(?:pro )?(?:[3579] )?(?:pro )?(\d{4}[a-z0-9]{0,3}))\b")
NOT_NEW=re.compile(r"\b(?:cu|demo|2nd|like new|da su dung|trung bay|thanh ly|refurbished|renew)\b")
ARTICLE=re.compile(r"\b(?:lua chon|duoc ban|danh gia|so sanh|lo diem|hieu suat)\b")
# Dung lượng, tốc độ và tên chuẩn không phải mã sản phẩm.
NOT_CODE=re.compile(r"ddr\d.*|.*\d+hz.*|\d+x\d+.*|\d+(?:gb|tb|mhz|ghz|gbps|mbs|hz|inch|rpm|w).*|.*(?:mhz|gbps)")


def product_keys(category:str,name:str,specs:dict) -> list[tuple]:
    """Khóa nhận dạng cùng một sản phẩm ở nhiều cửa hàng. CPU theo model và kiểu đóng gói, bo mạch theo tên và chuẩn RAM,
    nhóm khác theo mã nhà sản xuất từ 9 ký tự có cả chữ và số. Hàng cũ không có khóa."""
    title=fold(name)
    if NOT_NEW.search(title):
        return []
    if category=="cpu":
        if title_category(name)!="cpu" or ARTICLE.search(title):
            return []
        models={("amd" if ryzen else "intel",core or ultra or ryzen) for core,ultra,ryzen in CPU_MODEL.findall(title)}
        pack="tray" if re.search(r"\btray\b|khong box",title) else "mpk" if "mpk" in title else "box"
        return [(category,*models.pop(),pack)] if len(models)==1 else []
    if category=="mainboard":
        words=re.sub(r"\([^)]*\)|\b(?:mainboard|motherboard|bo mach chu|pc|ddr[345])\b"," ",title)
        words=frozenset(re.findall(r"[a-z0-9]+",re.sub(r"(?<=\w)[-/.](?=\w)","",words)))
        return [(category,words,specs["ddr"])] if len(words)>=3 and specs.get("ddr") else []
    codes={re.sub(r"[-/.]","",code) for code in re.findall(r"[a-z0-9]+(?:[-/.][a-z0-9]+)*",title)}
    return [(category,code) for code in sorted(codes) if len(code)>=9 and re.search(r"\d",code) and re.search(r"[a-z]",code) and not NOT_CODE.fullmatch(code)]


def same_product(products:list[tuple]) -> bool:
    """Nhóm (cửa hàng, thông số) có cùng khóa chỉ là một sản phẩm khi dung lượng, socket không mâu thuẫn
    và không cửa hàng nào bán hai mẫu trong nhóm, vì khi đó thường là hai màu hoặc hai phiên bản."""
    shops=[shop for sellers,_ in products for shop in sellers]
    keys=("capacity_gb","vram_gb","socket","ddr","wattage")
    return len(shops)==len(set(shops)) and all(len({specs[key] for _,specs in products if key in specs})<2 for key in keys)


def populate_candidates(db) -> int:
    rows=list(db.execute(select(Component,ComponentSpec,Offer.id,Offer.retailer,Offer.sku)
        .join(ComponentSpec,Component.id==ComponentSpec.component_id)
        .join(Offer,Offer.component_id==Component.id)
        .where(Component.active.is_(True),Component.model.is_not(None))))
    grouped=defaultdict(list)
    seen=set()
    pending=[]
    for product,spec,offer_id,shop,sku in rows:
        key=(product.category,fold(product.model or ""))
        if len(key[1])<5:
            continue
        block=grouped[key]
        for other,other_spec,other_offer,other_shop,other_sku in block[:30]:
            if product.id==other.id or shop==other_shop or identity_conflicts(spec.values,other_spec.values):
                continue
            score=round(100*SequenceMatcher(None,fold(product.name),fold(other.name)).ratio())
            if sku and other_sku and sku==other_sku:
                score=min(99,score+8)
            pair=(offer_id,other.id)
            if score>=75 and pair not in seen:
                seen.add(pair)
                pending.append(dict(offer_id=offer_id,candidate_id=other.id,score=score,status="pending"))
        block.append((product,spec,offer_id,shop,sku))
    for index in range(0,len(pending),300):
        db.execute(insert(MatchCandidate).values(pending[index:index+300]).prefix_with("IGNORE"))
    return len(pending)
