"""Đọc nguồn lưu trữ và thu thập trang công khai đã được bật."""
import csv
import json
import time
from collections import Counter
from datetime import datetime
from urllib.parse import urlsplit

import httpx
from bs4 import BeautifulSoup
from protego import Protego

from backend.app.database import ROOT
from backend.app.source_rights import REFERENCE_ONLY_RETAILERS
from .normalization import MERGED, SOURCES, clean, money, retailer_for, safe_url

AGENT = "PCInsightAI/0.1"
HEADERS = {"User-Agent": AGENT, "Accept": "text/html, text/plain;q=0.9"}


def read_csv(relative: str) -> list[dict]:
    with (ROOT / "legacy" / relative).open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def extract_archives(selected: list[str]) -> dict[str, list[tuple[dict, dict]]]:
    """Ghép thông số với bản quan sát gốc theo URL nhà bán lẻ."""
    merged = {}
    for filename, category in MERGED.items():
        for row in read_csv(f"03_data_train/data/ALL_{filename}.csv"):
            url = safe_url(row.get("product_url") or row.get("url") or "")
            if url and retailer_for(url) in selected:
                merged.setdefault(url, dict(row, _category=category))
    records = {code: [] for code in selected}
    for code in selected:
        for filename in SOURCES[code][2:]:
            for row in read_csv(filename):
                url = safe_url(row.get("url") or row.get("product_url") or "")
                extra = merged.pop(url, {})
                if url and retailer_for(url) != code:
                    continue
                records[code].append((row, extra))
    for url, row in merged.items():
        records[retailer_for(url)].append(({}, row))
    return records


def request_page(client: httpx.Client, url: str) -> httpx.Response:
    for attempt in range(3):
        try:
            response = client.get(url)
        except httpx.TransportError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
            continue
        if response.status_code in {408, 502, 503, 504} and attempt < 2:
            delay = response.headers.get("retry-after", "")
            if delay and (not delay.isascii() or not delay.isdigit() or int(delay) > 60):
                response.raise_for_status()
            time.sleep(max(2 ** attempt, int(delay)) if delay else 2 ** attempt)
            continue
        response.raise_for_status()
        return response
    raise RuntimeError("Không nhận được phản hồi.")


def json_ld_product(html: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")
    for block in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(block.get_text())
        except ValueError:
            continue
        queue = data if isinstance(data, list) else [data]
        while queue:
            item = queue.pop(0)
            if not isinstance(item, dict):
                continue
            kind = item.get("@type")
            if kind == "Product" or isinstance(kind,list) and "Product" in kind:
                return item
            if isinstance(item.get("@graph"), list):
                queue.extend(item["@graph"])
    return None


def product_price(item: dict, url: str) -> tuple[dict, int, int | None] | None:
    """Chỉ chọn giá bán VND của offer xác định. Bỏ qua giá khoảng và biến thể mơ hồ."""
    offers = item.get("offers") or {}
    if isinstance(offers,list):
        matches = [entry for entry in offers if isinstance(entry, dict) and clean(entry.get("url")) == url]
        offers = matches[0] if len(matches)==1 else offers[0] if len(offers)==1 else None
    if not isinstance(offers,dict) or offers.get("priceCurrency")!="VND":
        return None
    if offers.get("@type") not in (None,"Offer"):
        return None
    amount=money(offers.get("price"))
    if amount is None:
        return None
    specs=offers.get("priceSpecification") or []
    specs=specs if isinstance(specs,list) else [specs]
    old={money(spec.get("price")) for spec in specs if isinstance(spec,dict) and spec.get("priceCurrency")=="VND"
          and str(spec.get("priceType","")).rsplit("/",1)[-1]=="StrikethroughPrice"}
    listed=next(iter(old)) if len(old)==1 else None
    return offers,amount,listed if listed and listed>=amount else None


def microdata_offer(html: str) -> tuple[str, dict] | None:
    """Đọc giá từ thuộc tính itemprop khi trang không có Product JSON-LD đầy đủ."""
    soup = BeautifulSoup(html, "html.parser")
    price, currency = soup.select_one('meta[itemprop="price"]'), soup.select_one('[itemprop="priceCurrency"]')
    title, stock = soup.select_one("h1"), soup.select_one('[itemprop="availability"]')
    if not price or not currency or currency.get("content")!="VND" or not title:
        return None
    return title.get_text(" ",strip=True), {"priceCurrency":"VND","price":price.get("content"),
                                           "availability":stock.get("href") if stock else None}


def unpriced(offers) -> bool:
    """Trang còn tồn tại nhưng cửa hàng ghi giá 0, tức là không còn niêm yết giá."""
    return isinstance(offers,dict) and offers.get("priceCurrency")=="VND" and str(offers.get("price")).strip() in {"0","0.0"}


def extract_live(code: str, urls: list[tuple[str, str]]) -> tuple[list[tuple[dict, dict]], dict]:
    """Đọc JSON-LD khi robots.txt cho phép. URL lấy từ danh mục đã có."""
    origin = SOURCES[code][1]
    output, failures, attempted, gone, missing = [], Counter(), 0, [], []
    with httpx.Client(headers=HEADERS, timeout=12, follow_redirects=False, trust_env=False) as client:
        robots_response=request_page(client,origin+"/robots.txt")
        if not robots_response.headers.get("Content-Type","").lower().startswith("text/plain"):
            raise RuntimeError("robots.txt không trả về nội dung văn bản.")
        robot=Protego.parse(robots_response.text)
        delay = max(2, robot.crawl_delay(AGENT) or 0)
        rate = robot.request_rate(AGENT)
        if rate:
            delay = max(delay, rate.seconds / max(rate.requests, 1))
        for url, category in urls:
            target=urlsplit(url)
            if target.scheme!="https" or target.netloc!=urlsplit(origin).netloc or retailer_for(url)!=code:
                failures["invalid_url"] += 1
                continue
            if not robot.can_fetch(url,AGENT):
                failures["robots_disallowed"] += 1
                continue
            time.sleep(delay)
            attempted += 1
            try:
                try:
                    response=request_page(client,url)
                except httpx.HTTPStatusError as exc:
                    moved=urlsplit(str(httpx.URL(url).join(exc.response.headers.get("location",""))))
                    if exc.response.status_code not in {301,308} or (moved.scheme,moved.netloc)!=(target.scheme,target.netloc) or not robot.can_fetch(moved.geturl(),AGENT):
                        raise
                    time.sleep(delay)
                    response=request_page(client,moved.geturl())
            except httpx.HTTPStatusError as exc:
                status=exc.response.status_code
                if status in {404,410}:
                    gone.append(url)
                    continue
                failures[f"http_{status}"] += 1
                if status in {301,308}:
                    missing.append(url)
                if status in {401,403,429}:
                    break
                continue
            except httpx.HTTPError:
                failures["network_error"] += 1
                continue
            item=json_ld_product(response.text)
            page_url=str(response.url)
            if not item or not clean(item.get("name")) or not item.get("offers"):
                fallback=microdata_offer(response.text)
                if fallback is None:
                    failures["missing_product"] += 1
                    missing.append(url)
                    continue
                item={**(item or {}),"name":fallback[0],"offers":fallback[1]}
            price=product_price(item,page_url)
            if price is None and unpriced(item.get("offers")):
                price=(item["offers"],None,None)
            if price is None:
                failures["missing_vnd_price"] += 1
                continue
            offer,amount,listed=price
            brand = item.get("brand")
            stock = {"InStock":"còn hàng","OutOfStock":"hết hàng"}.get(str(offer.get("availability","")).rsplit("/",1)[-1])
            if code=="nguyencongpc" and amount and stock=="hết hàng" and "Thêm vào giỏ" in response.text:
                stock = None  # Cửa hàng ghi OutOfStock cho cả hàng vẫn nhận đặt mua.
            output.append(({
                "url": url, "product_name": item.get("name"), "category": category,
                "current_price": amount, "original_price": listed, "sku": item.get("sku"),
                "stock_status": stock,
                "scraped_at": datetime.now().isoformat(timespec="seconds"),
                "brand": None if code in REFERENCE_ONLY_RETAILERS else brand.get("name") if isinstance(brand,dict) else brand,
            }, {}))
    if output:  # Không đọc được trang nào thì có thể cửa hàng đang chặn, nên giữ giá cũ.
        gone += missing
    return output, {"selected":len(urls),"attempted":attempted,"extracted":len(output),"failures":dict(failures),"gone":gone}
