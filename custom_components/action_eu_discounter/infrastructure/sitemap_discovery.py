"""Sitemap-first discovery of public Action.com storefront URLs.

XML indexes describe available pages, not prices, promotion membership or inventory.
Only the selected locale is fetched; no product or store-detail crawl is performed.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, fields
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

from ..domain.models import CategoryNode, LocaleInfo
from .html_discovery import (
    StorefrontEndpoints,
    discover_endpoints_from_links,
    discover_storefront_endpoints,
)
from .http_client import ActionHttpClient, ActionHttpError

_LOGGER = logging.getLogger(__name__)
_NAMESPACE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
_DISCOVERY_FILES = ("category-sitemap.xml", "content-sitemap.xml", "store-sitemap.xml")
_CACHE_SECONDS = 24 * 60 * 60
_FALLBACK_CACHE_SECONDS = 60 * 60


@dataclass(frozen=True, slots=True)
class SitemapEntry:
    """A published page or sitemap and its optional modification date."""

    url: str
    lastmod: str | None = None


def locale_path(locale: LocaleInfo, url: str) -> tuple[str, ...] | None:
    """Accept only HTTPS URLs belonging to this exact Action.com storefront."""
    try:
        parsed = urlsplit(url)
        base = urlsplit(locale.base_url)
        if parsed.scheme != "https" or parsed.netloc != base.netloc:
            return None
        if parsed.query or parsed.fragment:
            return None
        parts = tuple(unquote(part) for part in parsed.path.strip("/").split("/"))
        if not parts or parts[0] != locale.hreflang:
            return None
        if any(part in ("", ".", "..") or "/" in part or "\\" in part for part in parts):
            return None
        return parts[1:]
    except ValueError:
        return None


def parse_sitemap(locale: LocaleInfo, xml: str, *, index: bool = False) -> list[SitemapEntry]:
    """Parse namespaced sitemap XML, ignoring duplicate and foreign URLs."""
    # Sitemaps never require DTDs or entity declarations.
    if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
        raise ValueError("Unexpected DTD or entity in sitemap")
    root = ET.fromstring(xml)
    if root.tag != _NAMESPACE + ("sitemapindex" if index else "urlset"):
        raise ValueError("Unexpected sitemap root")
    entries: dict[str, SitemapEntry] = {}
    for element in root.findall(_NAMESPACE + ("sitemap" if index else "url")):
        url = (element.findtext(_NAMESPACE + "loc") or "").strip()
        if locale_path(locale, url) is not None:
            entries.setdefault(url, SitemapEntry(url, element.findtext(_NAMESPACE + "lastmod")))
    return list(entries.values())


def localized_login_from_sitemap(locale: LocaleInfo, xml: str) -> str | None:
    """Match the published localized equivalent of the German login page."""
    if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
        return None
    root = ET.fromstring(xml)
    for entry in root.findall(_NAMESPACE + "url"):
        alternates = {
            link.get("hreflang", "").lower(): link.get("href", "")
            for link in entry.findall("{http://www.w3.org/1999/xhtml}link")
        }
        loc = entry.findtext(_NAMESPACE + "loc", "").strip()
        german = "https://www.action.com/de-de/anmelden"
        if not any(url.rstrip("/") == german for url in (loc, alternates.get("de-de", ""))):
            continue
        target = alternates.get(locale.hreflang, loc)
        parts = locale_path(locale, target)
        if parts and len(parts) == 1:
            return target
    return None


async def discover_login_url(session, locale: LocaleInfo, fallback: str) -> str:
    """Prefer the provider's generic sitemap when choosing a translated login path."""
    from aiohttp import ClientError

    if locale.hreflang == "de-de":
        return fallback
    try:
        async with asyncio.timeout(5), session.get(
            locale.base_url + "generic-sitemap.xml", allow_redirects=False
        ) as response:
            if response.status == 200:
                xml = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    xml.extend(chunk)
                    if len(xml) > 2**21:
                        return fallback
                return localized_login_from_sitemap(locale, xml.decode("utf-8")) or fallback
    except (ClientError, TimeoutError, ValueError, ET.ParseError):
        pass
    return fallback


def _label(slug: str) -> str:
    """Return a readable fallback; XML does not contain localized display names."""
    return slug.replace("--", " & ").replace("-", " ").strip().capitalize()


def endpoints_from_sitemaps(
    locale: LocaleInfo, documents: dict[str, list[SitemapEntry]],
) -> StorefrontEndpoints:
    """Resolve landing pages and categories without requesting HTML."""
    categories: list[CategoryNode] = []
    links: list[tuple[str, str]] = []
    preview_url = None
    store_detail_urls = []
    for entry in documents.get("category-sitemap.xml", []):
        parts = locale_path(locale, entry.url)
        if parts and len(parts) >= 2 and parts[0] == "c":
            # Keep the complete category path so profiles can target sitemap-listed
            # subcategories without collapsing them into their parent category.
            path = parts[1:]
            slug = "/".join(path)
            parent_slug = "/".join(path[:-1]) or None
            categories.append(CategoryNode(slug, _label(path[-1]), entry.url, parent_slug))
    categories.sort(key=lambda category: tuple(category.slug.casefold().split("/")))
    for entry in documents.get("content-sitemap.xml", []):
        parts = locale_path(locale, entry.url)
        if not parts:
            continue
        if parts == ("app", "kommende-wochenangebote"):
            preview_url = entry.url
            continue
        # A brochure, app preview, or seasonal subpage is not a weekly-deals feed.
        if len(parts) == 1 and parts[0] not in ("prospekt", "folder"):
            links.append((entry.url, _label(parts[-1])))
        elif len(parts) == 2 and parts[0] == "moment":
            links.append((entry.url, _label(parts[-1])))
        elif len(parts) == 2:
            # Localized recall pages can live below the customer service section.
            links.append((entry.url, _label(parts[-1])))
    for entry in documents.get("store-sitemap.xml", []):
        parts = locale_path(locale, entry.url)
        if parts and len(parts) == 1:
            links.append((entry.url, _label(parts[0])))
        elif parts and len(parts) == 2:
            store_detail_urls.append(entry.url)
    # Prefer root landing pages over nested pages; the same localized matcher is
    # shared with the HTML fallback.
    links.sort(key=lambda link: len(locale_path(locale, link[0]) or ()))
    result = discover_endpoints_from_links(locale, links, categories)
    # Only root URLs can represent current deals or new arrivals.
    values = {field.name: getattr(result, field.name) for field in fields(result)}
    for key in ("weekly_deals_url", "new_arrivals_url"):
        if values[key] and len(locale_path(locale, values[key]) or ()) != 1:
            values[key] = None
    values["preview_url"] = preview_url
    values["store_detail_urls"] = tuple(store_detail_urls)
    return StorefrontEndpoints(**values)


class SitemapDiscovery:
    """Cache per-market XML discovery and use homepage HTML only for missing fields."""

    def __init__(self, http: ActionHttpClient) -> None:
        self._http = http
        self._cache: dict[str, tuple[float, StorefrontEndpoints]] = {}
        self._lock = asyncio.Lock()

    async def _read(self, url: str) -> str:
        return await self._http.get_text(url, headers={"Accept": "application/xml, text/xml"})

    async def _discover(self, locale: LocaleInfo) -> StorefrontEndpoints:
        index = parse_sitemap(
            locale, await self._read(f"{locale.base_url}language-sitemap.xml"), index=True
        )
        documents: dict[str, list[SitemapEntry]] = {}
        for entry in index:
            name = urlsplit(entry.url).path.rsplit("/", 1)[-1]
            if name not in _DISCOVERY_FILES or name in documents:
                continue
            try:
                documents[name] = parse_sitemap(locale, await self._read(entry.url))
            except ActionHttpError as err:
                if err.retry_after is not None:
                    raise
                _LOGGER.debug("Sitemap unavailable: %s", entry.url)
            except (ET.ParseError, ValueError):
                _LOGGER.debug("Invalid sitemap: %s", entry.url)
        return endpoints_from_sitemaps(locale, documents)

    async def get_endpoints(self, locale: LocaleInfo) -> StorefrontEndpoints:
        async with self._lock:
            cached = self._cache.get(locale.hreflang)
            if cached and cached[0] > time.monotonic():
                return cached[1]
            try:
                result = await self._discover(locale)
            except ActionHttpError as err:
                if err.retry_after is not None:
                    raise
                result = StorefrontEndpoints()
            except (ET.ParseError, ValueError):
                result = StorefrontEndpoints()
            missing = [field.name for field in fields(result)
                       if field.name not in ("preview_url", "store_detail_urls") and not getattr(result, field.name)]
            if missing:
                # Do not replace good XML values with HTML-derived guesses.
                try:
                    fallback = discover_storefront_endpoints(
                        locale, await self._http.get_text(locale.base_url)
                    )
                except ActionHttpError as err:
                    if err.retry_after is not None or not any(
                        getattr(result, field.name) for field in fields(result)
                    ):
                        raise
                    _LOGGER.debug("Homepage fallback unavailable for %s", locale.hreflang)
                else:
                    result = StorefrontEndpoints(**{
                        field.name: getattr(result, field.name) or getattr(fallback, field.name)
                        for field in fields(result)
                    })
            self._cache[locale.hreflang] = (
                time.monotonic() + (_FALLBACK_CACHE_SECONDS if missing else _CACHE_SECONDS),
                result,
            )
            return result
