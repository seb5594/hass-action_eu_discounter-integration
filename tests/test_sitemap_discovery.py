"""Sitemap-first tests based on the German XML layout captured on 2026-11-29."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale
from custom_components.action_eu_discounter.infrastructure.sitemap_discovery import (
    SitemapDiscovery,
    endpoints_from_sitemaps,
    parse_sitemap,
)

LOCALE = get_locale("de-de")
BASE = LOCALE.base_url
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"


def xml(paths, index=False):
    root, entry = ("sitemapindex", "sitemap") if index else ("urlset", "url")
    body = "".join(f"<{entry}><loc>{url}</loc><lastmod>2026-11-28</lastmod></{entry}>" for url in paths)
    return f'<{root} xmlns="{NS}">{body}</{root}>'


def test_sitemap_parses_only_selected_market():
    entries = parse_sitemap(LOCALE, xml([
        BASE + "p/3007134/c-c-eiskratzer/",
        BASE + "p/3007134/c-c-eiskratzer/",
        "https://www.action.com/nl-nl/p/3007134/test/",
        "https://example.org/de-de/p/3007134/test/",
    ]))
    assert len(entries) == 1
    assert entries[0].lastmod == "2026-11-28"
    with pytest.raises(ValueError):
        parse_sitemap(LOCALE, '<!DOCTYPE urlset><urlset/>')


def test_sitemap_discovery_and_cache_without_homepage():
    documents = {
        "category-sitemap.xml": ["c/wohnen/", "c/wohnen/bettwasche/"],
        "content-sitemap.xml": [
            "prospekt/", "app/kommende-wochenangebote/", "wochenangebote/", "neu/",
            "moment/weihnachten/", "moment/weihnachten/weihnachtskugeln/",
            "kundendienstseite/wichtige-produktinformation/",
        ],
        "store-sitemap.xml": ["laden/", "laden/l/ingolstadt-bayern/", "laden/augsburg/"],
    }
    responses = {BASE + "language-sitemap.xml": xml([BASE + key for key in documents], True)}
    responses.update({BASE + key: xml([BASE + path for path in paths])
                      for key, paths in documents.items()})
    http = AsyncMock()
    http.get_text.side_effect = lambda url, **kwargs: responses[url]

    async def run():
        discovery = SitemapDiscovery(http)
        first = await discovery.get_endpoints(LOCALE)
        assert first == await discovery.get_endpoints(LOCALE)
        assert first.weekly_deals_url == BASE + "wochenangebote/"
        assert first.new_arrivals_url == BASE + "neu/"
        assert first.stores_url == BASE + "laden/"
        assert first.recalls_url == BASE + "kundendienstseite/wichtige-produktinformation/"
        assert [category.slug for category in first.categories] == ["wohnen", "wohnen/bettwasche"]
        assert first.categories[1].parent_slug == "wohnen"
        assert [moment.slug for moment in first.moments] == ["weihnachten"]
        assert http.get_text.await_count == 4

    asyncio.run(run())


def test_preview_is_not_a_current_week_feed():
    documents = {"content-sitemap.xml": parse_sitemap(
        LOCALE, xml([BASE + "app/kommende-wochenangebote/", BASE + "prospekt/"])
    )}
    assert endpoints_from_sitemaps(LOCALE, documents).weekly_deals_url is None


def test_rate_limit_does_not_trigger_extra_requests():
    http = AsyncMock()
    http.get_text.side_effect = ActionHttpError("rate limited", retry_after=60)
    with pytest.raises(ActionHttpError):
        asyncio.run(SitemapDiscovery(http).get_endpoints(LOCALE))
    assert http.get_text.await_count == 1


def test_login_uses_exact_market_alternate_and_rejects_foreign_origin():
    from custom_components.action_eu_discounter.infrastructure.sitemap_discovery import localized_login_from_sitemap
    from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale
    xml = """<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
      xmlns:xhtml="http://www.w3.org/1999/xhtml"><url>
      <loc>https://www.action.com/pl-pl/zaloguj-sie/</loc>
      <xhtml:link hreflang="de-DE" href="https://www.action.com/de-de/anmelden/"/>
      <xhtml:link hreflang="pl-PL" href="https://www.action.com/pl-pl/zaloguj-sie/"/>
      </url></urlset>"""
    assert localized_login_from_sitemap(get_locale("pl-pl"), xml) == "https://www.action.com/pl-pl/zaloguj-sie/"
    assert localized_login_from_sitemap(get_locale("pl-pl"), xml.replace("www.action.com/pl", "other.invalid/pl")) is None
