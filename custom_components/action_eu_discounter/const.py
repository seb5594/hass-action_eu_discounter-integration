"""Constants for the Action.com Non-Food-Discounter integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "action_eu_discounter"
DEFAULT_NAME = "Action.com (European Non-Food-Discounter)"
DEFAULT_SCAN_INTERVAL = timedelta(hours=6)

# Weekly deals switch on Tuesday around 19:30 local time for Wednesday's start.
DEAL_CHANGEOVER_WEEKDAY = 1  # Monday=0, Tuesday=1
DEAL_CHANGEOVER_HOUR = 19
DEAL_CHANGEOVER_MINUTE = 30

# Configuration & Options keys
CONF_HREFLANG = "hreflang"
CONF_COUNTRY_CODE = "country_code"
CONF_STORE_RADIUS_KM = "store_radius_km"
CONF_MAX_STORES = "max_stores"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SESSION_COOKIE = "session_cookie"
CONF_USER_PROFILES = "user_profiles"
CONF_ENABLE_SIDEBAR_PANEL = "enable_sidebar_panel"
# Native store zones are active zones and affect presence, so they are opt-in.
CONF_ENABLE_STORE_ZONES = "enable_store_zones"
DEFAULT_ENABLE_STORE_ZONES = False
CONF_PROFILE_SHOW_IN_PANEL = "show_in_panel"

CONF_PROFILE_ID = "profile_id"
CONF_PROFILE_NICKNAME = "nickname"
CONF_PROFILE_PERSON = "person_entity_id"
CONF_PROFILE_KEYWORDS = "keywords"
CONF_PROFILE_CATEGORIES = "categories"
CONF_PROFILE_INCLUDE_NEW = "include_new_arrivals"
CONF_PROFILE_INCLUDE_DEALS = "include_weekly_deals"
CONF_PROFILE_DEAL_SCOPE = "deal_scope"
CONF_PROFILE_ENABLED = "enabled"
CONF_PROFILE_NOTIFY_SERVICE = "notify_service"
CONF_PROFILE_NOTIFY_DATA = "notify_data_template"

DEAL_SCOPE_CURRENT = "current_week"
DEAL_SCOPE_CURRENT_AND_NEXT = "current_and_next_week"

DEFAULT_STORE_RADIUS_KM = 25.0
DEFAULT_MAX_STORES = 5

# Service names
SERVICE_RECEIPT_SEARCH = "receipt_search"
SERVICE_REFRESH_DATA = "refresh_data"
SERVICE_NOTIFY_PROFILE = "notify_profile"

ATTR_QUERY = "query"
ATTR_MAX_RECEIPTS = "max_receipts"
ATTR_PROFILE_ID = "profile_id"
ATTR_FORCE = "force"

PLATFORMS: tuple[str, ...] = (
    "geo_location",
    "sensor",
    "binary_sensor",
)
