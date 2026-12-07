"""Keep Action.com request diagnostics useful without exposing credentials."""

from __future__ import annotations

from custom_components.action_eu_discounter.infrastructure.http_client import (
    _graphql_error_summary,
)


def test_graphql_error_summary_keeps_only_short_error_codes_and_messages() -> None:
    payload = {
        "errors": [
            {
                "message": "Session is no longer valid",
                "extensions": {"code": "UNAUTHENTICATED"},
            },
            {"message": "Missing session"},
            {"message": "A third error"},
            {"message": "Truncated from diagnostics"},
        ],
        "request": {"cookie": "secret-session-cookie"},
    }

    summary = _graphql_error_summary(payload)

    assert summary == [
        "UNAUTHENTICATED: Session is no longer valid",
        "Missing session",
        "A third error",
    ]
    assert "secret-session-cookie" not in str(summary)
