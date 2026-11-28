"""Language-agnostic HTML/Next.js discovery helpers for any Action hrefLang storefront."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..domain.models import CategoryNode, LocaleInfo, MomentCollection


@dataclass(frozen=True, slots=True)
class StorefrontEndpoints:
    """Dynamically discovered locale-specific URLs from the storefront homepage."""

    categories: list[CategoryNode]
    moments: list[MomentCollection]
    new_arrivals_url: str | None
    weekly_deals_url: str | None
    recalls_url: str | None
    stores_url: str | None


def extract_next_data(html: str) -> dict | None:
    """Extract Next.js __NEXT_DATA__ JSON blob if present on the page."""
    soup = BeautifulSoup(html, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return None
    try:
        return json.loads(script.string)
    except json.JSONDecodeError:
        return None


def discover_storefront_endpoints(
    locale: LocaleInfo,
    html: str,
) -> StorefrontEndpoints:
    """Discover categories, moments, new/deals/recalls/stores links without hardcoded slugs.

    TODO(next-entity): Inspect '2. Startseite ...htm' and 'Footer.png' / 'Navtab Momente.png'
    to tighten the selector heuristics with exact data-testid attributes or Next.js
    __NEXT_DATA__ / RSC navigation props.
    """
    soup = BeautifulSoup(html, "html.parser")
    prefix = f"/{locale.hreflang.lower()}/"

    categories: dict[str, CategoryNode] = {}
    moments: dict[str, MomentCollection] = {}
    new_arrivals_url: str | None = None
    weekly_deals_url: str | None = None
    recalls_url: str | None = None
    stores_url: str | None = None

    # Generalized URL structure patterns across localized Action storefronts
    recall_pattern = re.compile(
        r"(wichtige-produktinformation|product-recall|terugroepact|rappel|retirada|richiamo|wycofanie)",
        re.IGNORECASE,
    )
    stores_pattern = re.compile(
        r"/(laden|winkels|magasins|stores|sklepy|negozi|tiendas|prodejny|predajne)/?$",
        re.IGNORECASE,
    )
    deals_pattern = re.compile(
        r"/(wochenangebote|weekactie|promo|ofertas|okazje|offerte|akce|akcie|weekly-deals)/?$",
        re.IGNORECASE,
    )
    new_pattern = re.compile(
        r"/(neu|nieuw|nouveau|new|nuevo|nowosci|novita|novinky)/?$",
        re.IGNORECASE,
    )

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        abs_url = urljoin(locale.base_url, href)
        label = " ".join(anchor.get_text(" ", strip=True).split())
        if not label or prefix not in abs_url.lower():
            continue

        rel_path = "/" + abs_url.lower().split(prefix, 1)[-1]

        if rel_path.startswith("/c/"):
            parts = [p for p in rel_path.split("/") if p]
            if len(parts) == 2:
                slug = parts[1]
                categories.setdefault(
                    slug,
                    CategoryNode(slug=slug, name=label, url=abs_url),
                )
        elif rel_path.startswith("/moment/"):
            parts = [p for p in rel_path.split("/") if p]
            if len(parts) >= 2:
                slug = parts[1]
                moments.setdefault(
                    slug,
                    MomentCollection(slug=slug, name=label, url=abs_url),
                )
        elif recall_pattern.search(rel_path) and recalls_url is None:
            recalls_url = abs_url
        elif stores_pattern.search(rel_path) and stores_url is None:
            stores_url = abs_url
        elif deals_pattern.search(rel_path) and weekly_deals_url is None:
            weekly_deals_url = abs_url
        elif new_pattern.search(rel_path) and new_arrivals_url is None:
            new_arrivals_url = abs_url

    return StorefrontEndpoints(
        categories=list(categories.values()),
        moments=list(moments.values()),
        new_arrivals_url=new_arrivals_url,
        weekly_deals_url=weekly_deals_url,
        recalls_url=recalls_url,
        stores_url=stores_url,
    )
