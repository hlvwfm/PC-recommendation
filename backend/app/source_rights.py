"""Giới hạn các nguồn công bố chỉ dành cho tham chiếu."""
from sqlalchemy import select
from .models import ComponentSpec, Offer

REFERENCE_ONLY_RETAILERS = ("gearvn",)


def reference_only_products():
    return select(Offer.component_id).where(Offer.retailer.in_(REFERENCE_ONLY_RETAILERS))


def reference_only(db,component_id:int) -> bool:
    return db.scalar(reference_only_products().where(Offer.component_id==component_id).limit(1)) is not None


def is_reference_url(value) -> bool:
    from urllib.parse import urlsplit
    host=(urlsplit(value).hostname or "") if isinstance(value,str) else ""
    return host=="gearvn.com" or host.endswith(".gearvn.com")
