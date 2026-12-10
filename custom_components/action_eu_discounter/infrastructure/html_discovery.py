"""Language-agnostic parsing helpers for Action.com's Next.js App Router storefronts.

Action.com's public website (``https://www.action.com/{hreflang}/``) is a server-side
rendered Next.js *App Router* application. Two machine-readable sources are embedded
in every page and are parsed here:

1. **Server-rendered DOM** - product cards, recall cards and navigation links are
   present as real HTML elements and are parsed with BeautifulSoup.
2. **React Server Components "flight" payload** - streamed through
   ``self.__next_f.push([...])`` script tags. It carries structured data that never
   reaches the DOM, most importantly the full store coordinate list on the
   store-locator page.

Historical note: older Action.com builds used a single ``__NEXT_DATA__`` JSON blob
(Next.js Pages Router). The current build no longer ships it, so
:func:`extract_next_data` is kept only as a backward-compatible shim and
:func:`extract_flight_payload` is the primary entry point.

This module is deliberately free of ``aiohttp`` and ``homeassistant`` imports so the
pure parsing logic can be unit-tested without network or framework dependencies.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from bs4.element import Tag

from ..domain.models import (
    CategoryNode,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
)

# A 7-digit number uniquely identifies an Action.com article across every market.
ARTICLE_CODE_RE = re.compile(r"\b(\d{7})\b")
# Product detail URLs follow ``/{hreflang}/p/{7-digit-code}/{slug}/`` in all markets.
PRODUCT_PATH_RE = re.compile(r"/p/(\d{7})(?:/|$)")
# EAN-13 barcodes are the only 13-digit tokens present on recall cards.
EAN13_RE = re.compile(r"\b(\d{13})\b")
# Flight payload chunks, e.g. ``self.__next_f.push([1,"..."])``.
_FLIGHT_PUSH_RE = re.compile(r"self\.__next_f\.push\(")
_JSON_DECODER = json.JSONDecoder()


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


def parse_product_cards(
    locale: LocaleInfo,
    html: str,
    *,
    is_new: bool = False,
    is_weekly_deal: bool = False,
    deal_week_scope: str = "current_week",
) -> list[ProductItem]:
    """Parse server-rendered ``product-card`` elements into :class:`ProductItem` objects.

    Note: Action.com does not publish prices on its web catalog, so ``price`` stays ``None``;
    only title, optional description, article code, image and URL are available online.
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
        image_url = _best_image_src(image)

        products.append(
            ProductItem(
                title=title or description or article_code,
                url=urljoin(locale.base_url, href),
                article_code=article_code,
                currency=locale.currency,
                category_name=description or None,
                is_new=is_new,
                is_weekly_deal=is_weekly_deal,
                deal_week_scope=deal_week_scope,
                image_url=image_url,
            )
        )
    return products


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
    """Pick the highest-resolution candidate from an ``<img>`` src/srcset."""
    if not isinstance(image, Tag):
        return None
    srcset = str(image.get("srcset") or "").strip()
    if srcset:
        candidates = [part.strip().split(" ")[0] for part in srcset.split(",") if part.strip()]
        if candidates:
            return candidates[-1]
    src = str(image.get("src") or "").strip()
    return src or None


def parse_product_image(html: str) -> str | None:
    """Extract the official product image from a product detail document.

    Leaflet hotspots do not always include ``photoUrls``.  The product page still
    publishes the same image through Open Graph/Twitter metadata, so this small
    parser lets an explicit refresh repair only the missing cards without storing
    the complete HTML document.
    """
    soup = BeautifulSoup(html, "html.parser")
    for selector in (
        'meta[property="og:image"]',
        'meta[name="twitter:image"]',
        'img[data-testid="product-image"]',
    ):
        element = soup.select_one(selector)
        if not isinstance(element, Tag):
            continue
        value = str(element.get("content") or _best_image_src(element) or "").strip()
        if value.startswith("https://"):
            return value
    # A few Next.js builds put the image only in the serialized flight payload.
    match = re.search(r'"(?:image|imageUrl|src)"\s*:\s*"(https:\\?/\\?/[^" ]+)"', html)
    if match:
        return match.group(1).replace("\\/", "/")
    return None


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
