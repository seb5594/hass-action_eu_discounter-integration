"""Regression tests for location enrichment without private home coordinates."""
import asyncio
import json
from unittest.mock import AsyncMock

from custom_components.action_eu_discounter.domain.models import StoreLocation
from custom_components.action_eu_discounter.domain.services import sort_stores_by_distance
from custom_components.action_eu_discounter.infrastructure.store_lookup import (
    StoreCoordinateLookup, apply_osm_tags, build_store_query, match_osm_store, sitemap_candidates,
)


def marker():
    return StoreLocation("3778", "Store 3778", "", "", "", "DE", 50.15763, 8.63467,
                         "https://www.action.com/de-de/laden/")


def element(**extra):
    return {"lat": 50.15763, "lon": 8.63467,
            "tags": {"shop": "variety_store", "name": "Action",
                     "addr:street": "Limescorso", "addr:housenumber": "8",
                     "addr:postcode": "60439", "addr:city": "Frankfurt am Main",
                     "opening_hours": "Mo-Sa 09:00-20:00", **extra}}


def test_match_and_enrich_public_coordinates():
    store = marker()
    tags = match_osm_store(store, [element()])
    assert tags
    enriched = apply_osm_tags(store, tags)
    assert (enriched.street, enriched.postal_code, enriched.city) == (
        "Limescorso 8", "60439", "Frankfurt am Main")
    assert enriched.opening_hours == {"osm": "Mo-Sa 09:00-20:00"}
    assert sort_stores_by_distance([enriched], 50, 8)[0].details_source == "OpenStreetMap"


def test_reject_wrong_brand_and_ambiguous_shop():
    assert match_osm_store(marker(), [element(name="Other")]) is None
    assert match_osm_store(marker(), [element(), element(**{"addr:housenumber": "9"})]) is None
    far = element()
    far["lat"] = 51
    assert match_osm_store(marker(), [far]) is None


def test_sitemap_selection():
    url = "https://www.action.com/de-de/laden/frankfurt-am-main-nordwestzentrum-limescorso-8/"
    tags = element()["tags"]
    store = apply_osm_tags(marker(), tags)
    assert sitemap_candidates(store, tags, [url]) == [url]
    assert sitemap_candidates(store, {**tags, "website": "https://example.org/"}, [url]) == [url]


def test_batch_and_persistent_cache():
    async def run():
        http = AsyncMock()
        http.get_text.return_value = json.dumps({"elements": [element()]})
        storage = AsyncMock()
        storage.async_load.return_value = {}
        lookup = StoreCoordinateLookup(http, storage)
        assert (await lookup.lookup([marker()]))["3778"]
        assert (await lookup.lookup([marker()]))["3778"]
        assert http.get_text.await_count == 1
        saved = storage.async_save.call_args.args[0]
        storage.async_load.return_value = saved
        assert (await StoreCoordinateLookup(http, storage).lookup([marker()]))["3778"]
        assert http.get_text.await_count == 1
    asyncio.run(run())


def test_query_uses_store_coordinates():
    query = build_store_query([marker()])
    assert "50.157630,8.634670" in query
    assert '["shop"]' in query


def test_official_route_address_requires_independent_match():
    from custom_components.action_eu_discounter.infrastructure.structured_details import (
        enrich_store_from_official_link,
    )
    url = "https://www.action.com/de-de/laden/frankfurt-am-main-nordwestzentrum-limescorso-8/"
    page = ('<h1>Frankfurt Nordwestzentrum</h1><a href="https://maps.google.com/maps/search/'
            'Action,%20Limescorso%208,%2060439%20Frankfurt%20am%20Main,%20DE">Route</a>'
            + "".join(f"<p>{day}</p><p>09:00 - 20:00</p>" for day in
                      ("Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag"))
            + "<p>Sonntag</p><p>Geschlossen</p>")
    assert enrich_store_from_official_link(marker(), url, page) == marker()
    store = apply_osm_tags(marker(), element()["tags"])
    detail = enrich_store_from_official_link(store, url, page)
    assert detail.store_url == url
    assert detail.details_source == "Action.com"
    assert detail.opening_hours["Sonntag"] == "Geschlossen"
    assert len(detail.opening_hours) == 7
    assert enrich_store_from_official_link(marker(), url, page,
                                           website_confirmed=True).street == "Limescorso 8"
