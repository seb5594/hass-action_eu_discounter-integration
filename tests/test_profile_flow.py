"""Tests covering the user-facing profile pipeline: identity, matching and digest.

Framework-independent: imports only the pure domain modules (no HA, no aiohttp).
"""

from __future__ import annotations

from custom_components.action_eu_discounter.domain.models import (
    NotificationChannel,
    ProductItem,
    UserAlertProfile,
)
from custom_components.action_eu_discounter.domain.services import (
    ANDROID_APP_PACKAGE,
    build_android_intent_url,
    match_products_for_profile,
    render_match_digest,
)


def _product(
    title: str,
    *,
    code: str | None = None,
    deal: bool = False,
    new: bool = False,
) -> ProductItem:
    return ProductItem(
        title=title,
        url=f"https://www.action.com/de-de/p/{code or '0000000'}/slug/",
        article_code=code,
        is_weekly_deal=deal,
        is_new=new,
    )


def test_profile_display_name_prefers_nickname_over_person_over_id() -> None:
    assert UserAlertProfile(profile_id="p1", nickname="Alex").display_name == "Alex"
    person_profile = UserAlertProfile(profile_id="p2", person_entity_id="person.sam")
    assert person_profile.display_name == "person.sam"
    assert UserAlertProfile(profile_id="fallback").display_name == "fallback"


def test_profile_entity_slug_is_alphanumeric_only() -> None:
    assert UserAlertProfile(profile_id="Alex & Sam!").entity_slug == "Alex___Sam"
    assert UserAlertProfile(profile_id="---").entity_slug == "profile"


def test_profile_without_person_entity_still_matches() -> None:
    """A standalone nickname-only profile still receives matches - no HA entity needed."""
    profile = UserAlertProfile(
        profile_id="partner",
        nickname="Partner",
        keywords=("stich", "grinch"),
    )
    products = [
        _product("Stich Plüschtier", code="3200001", new=True),
        _product("Unrelated widget", code="3200002", new=True),
    ]
    matches = match_products_for_profile(products, profile)
    assert len(matches) == 1
    assert matches[0].profile_id == "partner"
    assert "stich" in matches[0].matched_keywords


def test_profile_empty_watch_list_returns_no_matches() -> None:
    profile = UserAlertProfile(profile_id="idle")  # no keywords, no categories
    assert match_products_for_profile([_product("Anything", new=True)], profile) == []


def test_disabled_profile_does_not_match_products() -> None:
    profile = UserAlertProfile(
        profile_id="paused",
        nickname="Paused profile",
        keywords=("lamp",),
        enabled=False,
    )
    assert match_products_for_profile([_product("Lamp", new=True)], profile) == []


def test_disabled_profile_can_keep_matches_visible_when_panel_option_is_enabled() -> None:
    profile = UserAlertProfile(
        profile_id="paused-visible",
        nickname="Paused but visible",
        keywords=("lamp",),
        enabled=False,
        show_in_panel=True,
    )
    assert match_products_for_profile([_product("Lamp", new=True)], profile)


def test_render_match_digest_links_products_in_every_shape() -> None:
    profile = UserAlertProfile(profile_id="partner", nickname="Partner")
    matches = match_products_for_profile(
        [_product("Stich Plüschtier", code="3200001", new=True)],
        UserAlertProfile(profile_id="partner", nickname="Partner", keywords=("stich",)),
    )
    digest = render_match_digest(profile, matches, locale_country_name="Germany")
    assert "Partner" in digest.title
    assert "Germany" in digest.title
    url = "https://www.action.com/de-de/p/3200001/slug/"
    # Plain-text message includes the URL after an em dash - safe for every channel.
    assert url in digest.message
    assert "Stich" in digest.message
    assert "3200001" in digest.message
    # Markdown variant wraps the title with the same URL.
    assert f"[Stich Plüschtier [3200001]]({url})" in digest.markdown
    # Structured matches carry both title and url verbatim.
    assert digest.matches[0]["url"] == url
    assert digest.matches[0]["title"] == "Stich Plüschtier"
    assert digest.matches[0]["article_code"] == "3200001"
    assert digest.matches[0]["kind"] == "new"


def test_render_match_digest_without_matches_uses_plain_fallback() -> None:
    profile = UserAlertProfile(profile_id="partner", nickname="Partner")
    digest = render_match_digest(profile, [], locale_country_name="Germany")
    assert "No new" in digest.title
    assert "Nothing matched" in digest.message
    assert digest.matches == ()


def test_render_match_digest_truncates_long_lists() -> None:
    profile = UserAlertProfile(profile_id="x", nickname="x")
    products = [_product(f"Item {i}", code=f"30000{i:02d}", deal=True) for i in range(15)]
    matches = match_products_for_profile(
        products,
        UserAlertProfile(profile_id="x", nickname="x", keywords=("item",)),
    )
    digest = render_match_digest(profile, matches)
    assert "and 5 more" in digest.message
    assert "and 5 more" in digest.markdown
    # The preview itself is capped at MAX_PREVIEW_LINES (10 entries).
    assert len(digest.matches) == 10


def test_notification_channel_default_data_template_is_empty_dict() -> None:
    channel = NotificationChannel(service="notify.mobile_app_alex")
    assert channel.data_template == {}
    assert channel.service == "notify.mobile_app_alex"


def test_build_android_intent_url_targets_action_app_with_https_fallback() -> None:
    https_url = "https://www.action.com/de-de/p/3226886/smarte-deckenleuchte/"
    intent = build_android_intent_url(https_url)
    assert intent.startswith("intent://www.action.com/de-de/p/3226886/smarte-deckenleuchte/#Intent;")
    assert f"package={ANDROID_APP_PACKAGE}" in intent
    assert f"S.browser_fallback_url={https_url}" in intent
    assert intent.endswith(";end")


def test_build_android_intent_url_rejects_non_https() -> None:
    import pytest

    with pytest.raises(ValueError, match="https"):
        build_android_intent_url("http://insecure.example/")
