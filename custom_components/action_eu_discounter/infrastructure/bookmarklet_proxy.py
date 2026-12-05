"""Thin proxy around the Dynamic Browser Helper bookmarklet builder.

Having this as its own module keeps the caller (``browser_capture.py``) free of a
top-level import that would fail if DBH v2 is not installed - the proxy lazy-imports
the real builder only when the capture path is actually requested, so a user who
only ever uses the direct POST login never pays for DBH at all.

If DBH is unavailable at the time of use, the proxy falls back to a minimal in-line
bookmarklet with the same observable shape. This fallback is **functionally
equivalent** but intentionally lives here so the Action.com integration can keep
operating in degraded mode (manual cookie paste) while the user installs DBH.
"""

from __future__ import annotations

from urllib.parse import quote, urlencode


def build_bookmarklet(hass_base_url: str, request_id: str) -> str:
    """Return the ``javascript:``-prefixed bookmarklet, preferring DBH's own builder."""
    try:
        from custom_components.dynamic_browser_helper.infrastructure.bookmarklet import (
            build_bookmarklet as _dbh_build,
        )
    except ImportError:
        return _fallback_bookmarklet(hass_base_url, request_id)
    return _dbh_build(hass_base_url, request_id)


def _fallback_bookmarklet(hass_base_url: str, request_id: str) -> str:
    """Produce a safe, minimal bookmarklet when DBH is not installed.

    Semantics match ``dynamic_browser_helper.infrastructure.bookmarklet.build_bookmarklet``:
    on activation the ``Cookie`` header is URL-encoded into the return navigation. The
    receiving endpoint must still accept the ``cookies`` query parameter; this fallback
    is useful mainly during tests where DBH is not loaded.
    """
    base = hass_base_url.rstrip("/")
    query = urlencode({"id": request_id})
    capture_url = f"{base}/api/dynamic_browser_helper/capture?{query}"
    body = (
        "(function(){"
        "try{"
        "var c=document.cookie||'';"
        f"if(!c){{alert('No Action.com cookie found.');return;}}"
        f"location.href='{capture_url}'+'&cookies='+encodeURIComponent(c);"
        "}catch(e){alert('Action.com cookie transfer failed: '+e.message);}"
        "})();"
    )
    return "javascript:" + quote(body, safe="(){}[].,:;=+-_'<>?!/")
