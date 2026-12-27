"""Run in the original 5b112b9 backend against its demo snapshot."""
import json
from backend.app.database import SessionLocal
from recommendation.service import recommendations, RecommendRequest

rows = []
with SessionLocal() as db:
    for use in ["Gaming AAA", "Gaming eSports", "Dựng phim", "Lập trình", "Văn phòng"]:
        for millions in [20, 12, 16, 25, 30, 40, 60]:
            request = RecommendRequest(budget=millions*1_000_000, use_case=use)
            for build in recommendations(db, request, exclude_reference_only=True)["builds"]:
                parts = []
                for item in build["items"]:
                    offer = item["offer"]
                    parts.append(dict(category=item["category"], name=item["name"],
                        price=item["price"], quantity=item["quantity"], shop=offer["retailer_label"],
                        url=offer["url"], stock=offer["stock"], date=offer["observed_at"].isoformat()[:10],
                        capacity=item["specs"].get("capacity_gb"), vram=item["specs"].get("vram_gb")))
                checks = [c for c in build["checks"] if c["status"] != "compatible"]
                rows.append(dict(use=use, parts=parts, checks=checks, score=build["score"],
                    status=build["status"], total=build["total"], watts=build["estimated_psu_w"]))
print(json.dumps(rows,ensure_ascii=False,indent=2))
