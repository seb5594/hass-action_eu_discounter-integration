"""Keep Action.com request diagnostics useful without exposing credentials."""

from __future__ import annotations

import asyncio

import pytest
from aiohttp import ClientError

from custom_components.action_eu_discounter.infrastructure.http_client import (
    ActionHttpClient,
    ActionHttpError,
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


def test_graphql_transport_failure_logs_operation_and_client_version_without_cookie(caplog):
    class Response:
        status = 400
        content_type = "application/json"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def json(self, content_type=None):
            return {"errors": [{"message": "Session invalid"}]}

        def raise_for_status(self):
            raise ClientError("400 Bad Request")

    class Session:
        def post(self, *_args, **_kwargs):
            return Response()

    client = ActionHttpClient(Session())
    client.set_cookie_header("session=never-log-this")
    caplog.set_level("DEBUG")

    with pytest.raises(ActionHttpError) as caught:
        asyncio.run(
            client.post_json(
                "https://www.action.com/api/graphql",
                {"operationName": "ReceiptList"},
                {"x-client-version": "1.353"},
            )
        )

    assert caught.value.status == 400
    assert caught.value.graphql_errors == ("Session invalid",)
    assert "operation=ReceiptList client_version=1.353" in caplog.text
    assert "Session invalid" in caplog.text
    assert "never-log-this" not in caplog.text
