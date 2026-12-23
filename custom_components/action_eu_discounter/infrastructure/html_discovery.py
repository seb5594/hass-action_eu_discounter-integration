"""Language-agnostic parsing helpers for Action.com's Next.js App Router storefronts.

Action.com's public website (``https://www.action.com/{hreflang}/``) is a server-side
rendered Next.js *App Router* application. Two machine-readable sources are embedded
in every page and are parsed here:

1. **Server-rendered DOM** - product cards, recall cards and navigation links are
   present as real HTML elements and are parsed with BeautifulSoup.
2. **React Server Components "flight" payload** - streamed through
   ``self.__next_f.push([...])`` script tags. It carries structured data that never
   reaches the DOM, most importantly the full store coordinate list on the
   store-locator page and one ``{"product": {...}}`` object per listed product
   (current and regular price, unit price, image id, description, brand).

Historical note: older Action.com builds used a single ``__NEXT_DATA__`` JSON blob
(Next.js Pages Router). The current build no longer ships it, so
:func:`extract_next_data` is kept only as a backward-compatible shim and
:func:`extract_flight_payload` is the primary entry point.

This module is deliberately free of ``aiohttp`` and ``homeassistant`` imports so the
pure parsing logic can be unit-tested without network or framework dependencies.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urljoin, urlsplit

from bs4 import BeautifulSoup
from bs4.element import Tag

from ..domain.models import (
    CategoryNode,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
)

# Article numbers are 7 digits; long-running products still carry their old 6-digit one.
ARTICLE_CODE_PATTERN = r"\d{6,7}"
# Recall notices print 7-digit article numbers next to dates and batch numbers, so the
# free-text search there stays strict.
ARTICLE_CODE_RE = re.compile(r"\b(\d{7})\b")
# Product detail URLs follow ``/{hreflang}/p/{article-code}/{slug}/`` in all markets.
PRODUCT_PATH_RE = re.compile(rf"/p/({ARTICLE_CODE_PATTERN})(?:/|$)")
# EAN-13 barcodes are the only 13-digit tokens present on recall cards.
EAN13_RE = re.compile(r"\b(\d{13})\b")
# Flight payload chunks, e.g. ``self.__next_f.push([1,"..."])``.
_FLIGHT_PUSH_RE = re.compile(r"self\.__next_f\.push\(")
_JSON_DECODER = json.JSONDecoder()
# Every listed product is streamed as one ``{"product": {...}}`` object.
_FLIGHT_PRODUCT_MARKER = '{"product":'
_NEXT_PAGE_LINK_RE = re.compile(r"<link\b[^>]*\brel=\"next\"[^>]*>", re.IGNORECASE)
_HREF_RE = re.compile(r"\bhref=\"([^\"]+)\"", re.IGNORECASE)

# Product photos are served by Cloudinary. 640 px wide covers a product card on a
# high-density phone screen; the website's own 1920 px variant is about four times larger.
CARD_IMAGE_WIDTH = 640
_CLOUDINARY_UPLOAD = "https://asset.action.com/image/upload/"
_CLOUDINARY_PUBLIC_ID_RE = re.compile(
    r"(?:t_[a-z_]+/)?(?:w_\d+/)?(?P<public_id>[A-Za-z0-9_.-]+?)(?:\.(?:webp|png|jpe?g))?"
)


@dataclass(frozen=True, slots=True)
class RawStoreCoordinate:
    """Lightweight store entry as served by the ``/laden/`` map dataset.

    The store-locator page embeds every store as ``{"id", "geoLocation", ...}`` but
    without a name, address or opening hours (those live on each store's detail page,
    which is not reachable from this numeric id without an extra lookup).
    """

    store_id: str
    latitude: float
    longitude: float
    permanently_closed: bool = False


@dataclass(frozen=True, slots=True)
class StorefrontEndpoints:
    """Locale-specific landing URLs discovered from XML or the storefront homepage."""

    categories: list[CategoryNode] = field(default_factory=list)
    moments: list[MomentCollection] = field(default_factory=list)
    new_arrivals_url: str | None = None
    weekly_deals_url: str | None = None
    recalls_url: str | None = None
    stores_url: str | None = None
    preview_url: str | None = None
    store_detail_urls: tuple[str, ...] = ()


def extract_flight_payload(html: str) -> str:
    """Decode and concatenate every ``self.__next_f.push([...])`` string chunk.

    Each push call carries a JSON array whose last element is a JSON string literal
    holding a slice of the React flight stream. Decoding with :class:`json.JSONDecoder`
    unescapes the slice (turning ``\\"`` into ``"``) so the concatenated result can be
    searched with plain string/JSON tooling.
    """
    chunks: list[str] = []
    for match in _FLIGHT_PUSH_RE.finditer(html):
        start = match.end()
        try:
            value, _ = _JSON_DECODER.raw_decode(html, start)
        except (ValueError, json.JSONDecodeError):
            continue
        if isinstance(value, list):
            for element in value:
                if isinstance(element, str):
                    chunks.append(element)
    return "".join(chunks)


def extract_next_data(html: str) -> dict | None:
    """Return the legacy Next.js ``__NEXT_DATA__`` JSON blob if a page still ships one.

    Current Action.com builds use the App Router flight payload instead; prefer
    :func:`extract_flight_payload`. Retained for resilience against mixed builds.
    """
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if not isinstance(script, Tag) or not script.string:
        return None
    try:
        return json.loads(script.string)
    except json.JSONDecodeError:
        return None


def extract_json_array(text: str, key: str) -> list | None:
    """Return the JSON array assigned to ``"key":[...]`` using balanced-bracket scanning.

    Works on an unescaped flight payload (see :func:`extract_flight_payload`).
    """
    marker = f'"{key}":'
    cursor = text.find(marker)
    while cursor != -1:
        bracket = text.find("[", cursor + len(marker))
        if bracket == -1:
            return None
        depth = 0
        for index in range(bracket, len(text)):
            char = text[index]
            if char == "[":
                depth += 1
            elif char == "]":
                depth -= 1
                if depth == 0:
                    snippet = text[bracket : index + 1]
                    try:
                        return json.loads(snippet)
                    except json.JSONDecodeError:
                        break  # Malformed; try the next occurrence of the key.
        cursor = text.find(marker, cursor + len(marker))
    return None


def parse_store_coordinates(html: str) -> list[RawStoreCoordinate]:
    """Extract the full store coordinate dataset from the ``/laden/`` page.

    The map renders from a flight-payload array of
    ``{"id", "geoLocation": {"lat", "long"}, "permanentlyClosedDate"}`` objects that
    covers every store in the market (and a few cross-border ones). Permanently closed
    stores are flagged but still returned so callers can decide how to treat them.
    """
    flight = extract_flight_payload(html)
    raw_stores = extract_json_array(flight, "stores") or []
    stores: list[RawStoreCoordinate] = []
    for entry in raw_stores:
        if not isinstance(entry, dict):
            continue
        geo = entry.get("geoLocation") or {}
        store_id = str(entry.get("id") or "").strip()
        latitude = _to_float(geo.get("lat"))
        longitude = _to_float(geo.get("long") or geo.get("lon") or geo.get("lng"))
        if not store_id or latitude is None or longitude is None:
            continue
        stores.append(
            RawStoreCoordinate(
                store_id=store_id,
                latitude=latitude,
                longitude=longitude,
                permanently_closed=bool(entry.get("permanentlyClosedDate")),
            )
        )
    return stores


def parse_listing_products(
    locale: LocaleInfo,
    html: str,
    *,
    is_new: bool = False,
    is_weekly_deal: bool = False,
    deal_week_scope: str = "current_week",
) -> list[ProductItem]:
    """Parse one page of a product listing (new arrivals, weekly deals, search results).

    The structured product objects of the flight payload come first because they carry
    the regular price and the unit price. The rendered product cards are the fallback
    for a build that stops streaming them.
    """
    flags = {
        "is_new": is_new,
        "is_weekly_deal": is_weekly_deal,
        "deal_week_scope": deal_week_scope,
    }
    return parse_flight_products(locale, html, **flags) or parse_product_cards(
        locale, html, **flags
    )


def parse_flight_products(
    locale: LocaleInfo,
    html: str,
    *,
    is_new: bool = False,
    is_weekly_deal: bool = False,
    deal_week_scope: str = "current_week",
) -> list[ProductItem]:
    """Read the ``{"product": {...}}`` objects that back every rendered product card."""
    products: list[ProductItem] = []
    seen_codes: set[str] = set()
    for wrapper in _iter_flight_objects(extract_flight_payload(html), _FLIGHT_PRODUCT_MARKER):
        item = _product_from_flight(
            locale,
            wrapper.get("product"),
            is_new=is_new,
            is_weekly_deal=is_weekly_deal,
            deal_week_scope=deal_week_scope,
        )
        if item is None or item.article_code in seen_codes:
            continue
        seen_codes.add(item.article_code)
        products.append(item)
    return products


def parse_product_cards(
    locale: LocaleInfo,
    html: str,
    *,
    is_new: bool = False,
    is_weekly_deal: bool = False,
    deal_week_scope: str = "current_week",
) -> list[ProductItem]:
    """Parse server-rendered ``product-card`` elements into :class:`ProductItem` objects.

    The rendered card shows the current price only; regular and unit prices are read
    from the flight payload by :func:`parse_flight_products`.
    """
    soup = BeautifulSoup(html, "html.parser")
    products: list[ProductItem] = []
    seen_codes: set[str] = set()

    for card in soup.select('[data-testid="product-card"]'):
        if not isinstance(card, Tag):
            continue
        link = card.select_one('a[data-testid="product-card-link"], a[href*="/p/"]')
        if not isinstance(link, Tag):
            continue
        href = str(link.get("href", "")).strip()
        code_match = PRODUCT_PATH_RE.search(href)
        if not code_match:
            continue
        article_code = code_match.group(1)
        if article_code in seen_codes:
            continue
        seen_codes.add(article_code)

        title = _first_text(card, '[data-testid="product-card-title"]')
        description = _first_text(card, '[data-testid="product-card-description"]')
        image = card.select_one('img[data-testid="product-card-image"]')

        products.append(
            ProductItem(
                title=title or description or article_code,
                url=urljoin(locale.base_url, href),
                article_code=article_code,
                price=_card_price(card),
                currency=locale.currency,
                description=description,
                is_new=is_new,
                is_weekly_deal=is_weekly_deal,
                deal_week_scope=deal_week_scope,
                image_url=card_image_url(_best_image_src(image)),
            )
        )
    return products


def parse_next_page_url(html: str, page_url: str) -> str | None:
    """Return the listing's ``<link rel="next">`` target when it stays on the same listing.

    Only a ``?page=N`` variant of the current path is accepted, so a changed page layout
    can never lead the pagination somewhere else on the website.
    """
    tag = _NEXT_PAGE_LINK_RE.search(html)
    href = _HREF_RE.search(tag.group(0)) if tag else None
    if not href:
        return None
    candidate = urljoin(page_url, href.group(1).replace("&amp;", "&"))
    current, target = urlsplit(page_url), urlsplit(candidate)
    query = parse_qsl(target.query)
    if (
        (target.scheme, target.netloc, target.path) != (current.scheme, current.netloc, current.path)
        or len(query) != 1
        or query[0][0] != "page"
        or not query[0][1].isdigit()
    ):
        return None
    return candidate


def card_image_url(url: str | None) -> str | None:
    """Return the card-sized WebP variant of an Action.com product photo.

    Accepts both the bare Cloudinary id of the flight payload and an already transformed
    URL from the rendered card. Images from any other host are passed through unchanged.
    """
    if not url:
        return None
    if not url.startswith(_CLOUDINARY_UPLOAD):
        return url
    match = _CLOUDINARY_PUBLIC_ID_RE.fullmatch(url[len(_CLOUDINARY_UPLOAD):])
    if not match:
        return url
    return (
        f"{_CLOUDINARY_UPLOAD}t_digital_product_image/w_{CARD_IMAGE_WIDTH}/"
        f"{match.group('public_id')}.webp"
    )


def parse_recall_cards(locale: LocaleInfo, html: str) -> list[ProductRecall]:
    """Parse ``product-recall-warning`` cards from the recall page.

    Field labels (``Produktname und Marke``, ``Verkaufszeitraum`` ...) are localized per
    market, so values are recovered label-agnostically: the 7-digit article code from the
    linked ``asset.action.com`` PDF filename (and body text) and the EAN-13 from the body.
    """
    soup = BeautifulSoup(html, "html.parser")
    recalls: list[ProductRecall] = []
    seen: set[str] = set()

    for card in soup.select('[data-testid="product-recall-warning"]'):
        if not isinstance(card, Tag):
            continue
        pdf_link = card.select_one('a[href*="asset.action.com"]')
        pdf_url = str(pdf_link.get("href", "")).strip() if isinstance(pdf_link, Tag) else None
        text = " ".join(card.get_text(" ", strip=True).split())

        article_code = _recall_article_code(pdf_url, text)
        ean_match = EAN13_RE.search(text)
        dedup_key = article_code or pdf_url or text[:80]
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        recalls.append(
            ProductRecall(
                title=_recall_title(card, text),
                article_code=article_code,
                ean=ean_match.group(1) if ean_match else None,
                sales_period=None,
                batch_or_best_before=None,
                detail_url=pdf_url or locale.base_url,
                pdf_url=pdf_url,
            )
        )
    return recalls


def parse_top_level_categories(locale: LocaleInfo, html: str) -> list[CategoryNode]:
    """Extract the top-level ``Produkte`` categories (name + slug) from the navigation.

    Category URLs follow ``/{hreflang}/c/{slug}/``; a single path segment after ``/c/``
    denotes a top-level category. Names are read from the flight payload because the
    slug alone (e.g. ``essen--trinken``) is not a display name.
    """
    flight = extract_flight_payload(html)
    prefix = f"/{locale.hreflang.lower()}/c/"
    pattern = re.compile(
        r'"name":"(?P<name>[^"]{2,60})"[^}]{0,160}?'
        + re.escape(prefix)
        + r'(?P<slug>[a-z0-9-]+)/"'
    )
    categories: dict[str, CategoryNode] = {}
    for match in pattern.finditer(flight):
        slug = match.group("slug")
        if "/" in slug or slug in categories:
            continue
        categories[slug] = CategoryNode(
            slug=slug,
            name=match.group("name"),
            url=f"{locale.base_url}c/{slug}/",
        )
    return list(categories.values())


def discover_storefront_endpoints(locale: LocaleInfo, html: str) -> StorefrontEndpoints:
    """Discover new/deals/recalls/stores landing URLs and moments without hardcoded slugs.

    Link *text* and URL *slugs* differ in every market, so matching relies on generalized
    multilingual URL patterns rather than the ``de-de`` wording.
    """
    soup = BeautifulSoup(html, "html.parser")
    links = [
        (urljoin(locale.base_url, str(anchor["href"]).strip()),
         " ".join(anchor.get_text(" ", strip=True).split()))
        for anchor in soup.find_all("a", href=True)
        if isinstance(anchor, Tag)
    ]
    return discover_endpoints_from_links(locale, links, parse_top_level_categories(locale, html))


def discover_endpoints_from_links(
    locale: LocaleInfo,
    links: list[tuple[str, str]],
    categories: list[CategoryNode],
) -> StorefrontEndpoints:
    """Resolve localized landing pages from trusted storefront links."""
    prefix = f"/{locale.hreflang.lower()}/"

    moments: dict[str, MomentCollection] = {}
    new_arrivals_url: str | None = None
    weekly_deals_url: str | None = None
    recalls_url: str | None = None
    stores_url: str | None = None

    recall_pattern = re.compile(
        r"(wichtige-produktinformation|product-recall|terugroepact|rappel|retirada"
        r"|richiamo|wycofanie|stazeni|produktruckruf|opozив|изтегл)",
        re.IGNORECASE,
    )
    stores_pattern = re.compile(
        r"/(laden|winkels|magasins|stores|sklepy|negozi|tiendas|lojas|prodejny"
        r"|predajne|magazine|trgovine|trgovina|магазини)/?$",
        re.IGNORECASE,
    )
    deals_pattern = re.compile(
        r"/(wochenangebote|weekactie|promo|ofertas|okazje|offerte|akcie|akce"
        r"|weekly-deals|oferte|ponudbe|ponude|оферти|folder|prospekt)/?$",
        re.IGNORECASE,
    )
    new_pattern = re.compile(
        r"/(neu|nieuw|nouveau|new|nuevo|nowosci|novita|novinky|nou|novo"
        r"|novosti|ново)/?$",
        re.IGNORECASE,
    )

    for abs_url, label in links:
        lowered = abs_url.lower()
        if prefix not in lowered:
            continue
        rel_path = "/" + lowered.split(prefix, 1)[-1]

        if rel_path.startswith("/moment/"):
            parts = [part for part in rel_path.split("/") if part]
            if len(parts) >= 2:
                slug = parts[1]
                moments.setdefault(slug, MomentCollection(slug=slug, name=label, url=abs_url))
        elif recalls_url is None and recall_pattern.search(rel_path):
            recalls_url = abs_url
        elif stores_url is None and stores_pattern.search(rel_path):
            stores_url = abs_url
        elif weekly_deals_url is None and deals_pattern.search(rel_path):
            weekly_deals_url = abs_url
        elif new_arrivals_url is None and new_pattern.search(rel_path):
            new_arrivals_url = abs_url

    return StorefrontEndpoints(
        categories=categories,
        moments=list(moments.values()),
        new_arrivals_url=new_arrivals_url,
        weekly_deals_url=weekly_deals_url,
        recalls_url=recalls_url,
        stores_url=stores_url,
    )


def _to_float(value: object) -> float | None:
    """Coerce a string/number to float, returning None on failure."""
    if value is None:
        return None
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return None


def _first_text(root: Tag, selector: str) -> str | None:
    """Return the collapsed text of the first element matching selector, if any."""
    element = root.select_one(selector)
    if not isinstance(element, Tag):
        return None
    text = " ".join(element.get_text(" ", strip=True).split())
    return text or None


def _best_image_src(image: Tag | None) -> str | None:
    """Pick the highest-resolution candidate from an ``<img>`` src/srcset.

    :func:`card_image_url` scales Action.com photos down to the card size afterwards.
    """
    if not isinstance(image, Tag):
        return None
    srcset = str(image.get("srcset") or "").strip()
    if srcset:
        candidates = [part.strip().split(" ")[0] for part in srcset.split(",") if part.strip()]
        if candidates:
            return candidates[-1]
    src = str(image.get("src") or "").strip()
    return src or None


def _card_price(card: Tag) -> float | None:
    """Combine the separately rendered whole and fractional price parts of a card."""
    whole = re.sub(r"\D", "", _first_text(card, '[data-testid="product-card-price-whole"]') or "")
    fraction = re.sub(
        r"\D", "", _first_text(card, '[data-testid="product-card-price-fractional"]') or ""
    )
    if not whole:
        return None
    return _valid_amount(f"{whole}.{fraction or '0'}")


def _iter_flight_objects(flight: str, marker: str) -> Iterator[dict]:
    """Yield every JSON object in the flight text that starts with ``marker``."""
    position = flight.find(marker)
    while position != -1:
        try:
            value, _ = _JSON_DECODER.raw_decode(flight, position)
        except ValueError:
            value = None
        if isinstance(value, dict):
            yield value
        position = flight.find(marker, position + len(marker))


def _product_from_flight(
    locale: LocaleInfo,
    product: object,
    *,
    is_new: bool,
    is_weekly_deal: bool,
    deal_week_scope: str,
) -> ProductItem | None:
    """Map one flight product object; incomplete or foreign objects are skipped."""
    if not isinstance(product, dict):
        return None
    code = _flight_text(product.get("code"))
    title = _flight_text(product.get("title"))
    if not code or not title or not re.fullmatch(ARTICLE_CODE_PATTERN, code):
        return None
    prices = product.get("price") if isinstance(product.get("price"), dict) else {}
    price = _flight_amount(prices, "current")
    regular_price = _flight_amount(prices, "original")
    return ProductItem(
        title=title,
        url=_product_url(locale, product.get("href"), code),
        article_code=code,
        price=price,
        currency=_flight_text(prices.get("currencyCode")) or locale.currency,
        is_new=is_new,
        is_weekly_deal=is_weekly_deal,
        deal_week_scope=deal_week_scope,
        image_url=card_image_url(_flight_text(product.get("image"))),
        description=_flight_text(product.get("description")),
        brand=_flight_text(product.get("brand")),
        regular_price=(
            regular_price
            if price is not None and regular_price is not None and regular_price > price
            else None
        ),
        unit_price=_flight_unit_price(prices),
    )


def _product_url(locale: LocaleInfo, href: object, code: str) -> str:
    """Keep the official product URL; rebuild it when the payload points elsewhere."""
    if isinstance(href, str):
        url = urljoin(locale.base_url, href.strip())
        parts = urlsplit(url)
        if (
            parts.scheme == "https"
            and parts.netloc == urlsplit(locale.base_url).netloc
            and parts.path.startswith(f"/{locale.hreflang}/p/{code}/")
        ):
            return url
    return urljoin(locale.base_url, f"p/{code}/")


def _flight_text(value: object) -> str | None:
    """Return trimmed text; React placeholders such as ``$undefined`` count as missing."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    return text if text and not text.startswith("$") else None


def _flight_amount(prices: dict, key: str) -> float | None:
    """Read ``prices[key]["amount"]`` from a flight price object."""
    entry = prices.get(key)
    return _valid_amount(entry.get("amount")) if isinstance(entry, dict) else None


def _flight_unit_price(prices: dict) -> str | None:
    """Return the formatted unit price unless it only repeats the price.

    A package of exactly one piece, kilogram or litre shows its own price again
    ("3,99 €/st"); comparing the formatted price keeps this independent of the language.
    """
    unit = prices.get("unitInfo")
    current = prices.get("current")
    unit_text = _flight_text(unit.get("formatted")) if isinstance(unit, dict) else None
    price_text = _flight_text(current.get("formatted")) if isinstance(current, dict) else None
    if not unit_text or (price_text and unit_text.startswith(f"{price_text}/")):
        return None
    return unit_text


def _valid_amount(value: object) -> float | None:
    """Accept only finite, non-negative prices."""
    amount = _to_float(value)
    if amount is None or not math.isfinite(amount) or not 0 <= amount < 1e7:
        return None
    return amount


def _recall_article_code(pdf_url: str | None, text: str) -> str | None:
    """Recover the 7-digit article code from the PDF filename, then the body text."""
    if pdf_url:
        filename_match = re.search(r"[-_](\d{7})[-_.]", pdf_url)
        if filename_match:
            return filename_match.group(1)
    text_match = ARTICLE_CODE_RE.search(text)
    return text_match.group(1) if text_match else None


def _recall_title(card: Tag, text: str) -> str:
    """Use the card's first heading/short label as the title, falling back to body text."""
    heading = card.find(["h2", "h3", "h4", "strong"])
    if isinstance(heading, Tag):
        title = " ".join(heading.get_text(" ", strip=True).split())
        if title:
            return title
    return text[:120] if text else "Product recall notice"
