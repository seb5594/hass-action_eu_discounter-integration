"""Public Publitas viewer data (no account, browser session or private assets)."""
from __future__ import annotations

import asyncio
import json
import re
from datetime import date
from urllib.parse import urlencode, urljoin, urlsplit

from ..domain.models import ProductItem
from .html_discovery import ARTICLE_CODE_PATTERN, card_image_url
from .http_client import ActionHttpError

MAX_PAGES = 80
MAX_JSON_PAGES = 12
MAX_PRODUCT_REQUESTS = 250


def publication_metadata(html, final_url, promotion):
    """Read the viewer bootstrap JSON and reject a stale or unrelated publication."""
    match = re.search(r"\bvar\s+data\s*=\s*(\{)", html)
    if not match:
        raise ActionHttpError("Publication bootstrap data missing")
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[match.start(1):])
        slug = obj["slug"]
        count = obj["numPages"]
        token = obj["cacheToken"]
        canonical = obj["config"]["canonicalUrl"]
        path = urlsplit(canonical)
        origin = urlsplit(final_url)
        if (path.scheme != "https" or path.netloc != origin.netloc
                or path.path.strip("/") != slug or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug)
                or not isinstance(count, int) or not 1 <= count <= MAX_PAGES
                or not isinstance(token, str) or len(token) > 200):
            raise ValueError
        week = re.fullmatch(r"Promo(\d{4})Week(\d{1,2})", promotion["week_id"] or "")
        if not week or not re.search(rf"(?:^|[-_])0?{int(week[2])}[-_]{week[1]}(?:$|[-_])", slug):
            raise ValueError
        return canonical.rstrip("/"), count, token, obj["config"].get("layout")
    except (KeyError, TypeError, ValueError, AttributeError) as err:
        raise ActionHttpError("Invalid or stale publication metadata") from err


def spread_paths(count, layout):
    """Match the viewer's cover / two-page spread / back-cover rules."""
    if layout != "booklet":
        return [str(page) for page in range(1, count + 1)]
    return ["1"] + [f"{page}-{page+1}" if page < count else str(page)
                    for page in range(2, count+1, 2)]


def product_from_hotspot(locale, obj, base, promotion, scope):
    """Do not assume the Publitas internal product ID is an Action.com article code."""
    if not isinstance(obj, dict) or obj.get("stub"):
        return None
    title = str(obj.get("title") or obj.get("name") or "").strip()
    if not title:
        return None
    sku = str(obj.get("webshopIdentifier") or obj.get("sku") or "")
    code = sku if re.fullmatch(ARTICLE_CODE_PATTERN, sku) else None
    raw_url = obj.get("webshopUrl") or obj.get("url")
    url = None
    if isinstance(raw_url, str):
        candidate = urljoin(locale.base_url, raw_url)
        parsed = urlsplit(candidate)
        match = re.fullmatch(
            rf"/{re.escape(locale.hreflang)}/p/({ARTICLE_CODE_PATTERN})/[^/]+/?", parsed.path
        )
        if parsed.scheme == "https" and parsed.netloc == "www.action.com" and match:
            url = candidate
            code = match[1]
    product_id = str(obj.get("id") or "")
    if not url and product_id.isdigit():
        url = f"{base}/product/{product_id}"
    if not url:
        return None
    amount = obj.get("discountedPrice")
    if amount is None:
        amount = obj.get("price")
    try:
        price = float(amount)
        if not 0 <= price < 1e7:
            price = None
    except (TypeError, ValueError):
        price = None
    gtin = str(obj.get("gtin") or "")
    ean = gtin if re.fullmatch(r"\d{8,14}", gtin) else None
    photos = obj.get("photoUrls") or []
    image = next((p for p in photos if isinstance(p, str) and p.startswith("https://")), None) if isinstance(photos, list) else None
    return ProductItem(title, url, article_code=code, ean=ean, price=price, currency=locale.currency,
        image_url=card_image_url(image),
        is_weekly_deal=True, deal_week_scope=scope,
        valid_from=date.fromisoformat(promotion["valid_from"]),
        valid_to=date.fromisoformat(promotion["valid_to"]))


class LeafletGateway:
    """Read only the public viewer's published product hotspots and their details.

    Every poll loads the viewer page once to read the publication's version token.
    The product hotspots behind it (about 20 more requests) are read again only when
    the token changes, i.e. when Action.com republishes the leaflet.
    """

    def __init__(self, http):
        self._http = http
        # (hreflang, week id, scope) -> (version token, last offer day, products)
        self._cache = {}

    async def _array(self, url, token):
        result = []
        seen = set()
        cursor = "1"
        for _ in range(MAX_JSON_PAGES):
            if cursor in seen or not cursor.isdigit():
                raise ActionHttpError("Invalid publication cursor")
            seen.add(cursor)
            text, _, cursor = await self._http.get_public_page(
                url + "?" + urlencode({"version": token, "page": cursor}))
            try:
                items = json.loads(text)
            except ValueError as err:
                raise ActionHttpError("Publication JSON invalid") from err
            if not isinstance(items, list):
                raise ActionHttpError("Publication did not return a JSON list")
            result.extend(items)
            if not cursor:
                return result
        raise ActionHttpError("Publication pagination limit reached")

    async def products(self, locale, promotion, scope):
        url = promotion.get("leaflet_url")
        if not isinstance(url, str):
            return []
        key = (locale.hreflang, promotion.get("week_id"), scope)
        async with asyncio.timeout(110):
            html, final_url, _ = await self._http.get_public_page(url)
            base, pages, token, layout = publication_metadata(html, final_url, promotion)
            cached = self._cache.get(key)
            if cached and cached[0] == token:
                return list(cached[2])
            # The viewer fetches spreads.json first; the product data is loaded lazily by spread.
            await self._array(f"{base}/spreads.json", token)
            items = {}
            details = {}
            requests = 0
            for spread in spread_paths(pages, layout):
                hotspots = await self._array(f"{base}/page/{spread}/hotspots_data.json", token)
                for hotspot in hotspots:
                    if not isinstance(hotspot, dict) or hotspot.get("type") not in (
                            "product", "dynamicProduct", "generatedProduct"):
                        continue
                    for obj in hotspot.get("products") or []:
                        if not isinstance(obj, dict):
                            continue
                        pid = str(obj.get("id") or "")
                        if obj.get("stub") and pid.isdigit():
                            if pid not in details:
                                if requests >= MAX_PRODUCT_REQUESTS:
                                    raise ActionHttpError("Publication product request limit reached")
                                text, _, _ = await self._http.get_public_page(f"{base}/product/{pid}.json")
                                try:
                                    details[pid] = json.loads(text)
                                except ValueError as err:
                                    raise ActionHttpError("Publication product JSON invalid") from err
                                requests += 1
                            obj = details[pid]
                        item = product_from_hotspot(locale, obj, base, promotion, scope)
                        if item:
                            items.setdefault(item.article_code or item.url, item)
            if items:
                today = date.today()
                self._cache = {k: v for k, v in self._cache.items() if v[1] >= today}
                self._cache[key] = (
                    token,
                    date.fromisoformat(promotion["valid_to"]),
                    tuple(items.values()),
                )
            return list(items.values())
