"""Đề xuất đối chiếu sản phẩm trùng cho quản trị viên, không tự gộp khi không chắc chắn."""
from collections import defaultdict
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert

from backend.app.models import Component, ComponentSpec, MatchCandidate, Offer
from .normalization import fold


IDENTITY_FIELDS=("capacity_gb","vram_gb","socket","ddr","wattage","interface","form_factor")


def identity_conflicts(left:dict,right:dict) -> bool:
    return any(key in left and key in right and left[key]!=right[key] for key in IDENTITY_FIELDS)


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
