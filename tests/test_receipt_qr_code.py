"""Receipt QR images are generated locally without exposing payloads to third parties."""

from __future__ import annotations

import base64

from custom_components.action_eu_discounter.infrastructure.qr_code import svg_data_uri


def test_receipt_qr_svg_data_uri_contains_a_scannable_vector() -> None:
    uri = svg_data_uri("00134542511261010005773291648")

    assert uri is not None
    prefix, encoded = uri.split(",", maxsplit=1)
    svg = base64.b64decode(encoded)
    assert prefix == "data:image/svg+xml;base64"
    assert b"<svg" in svg
    assert b"<path" in svg
    assert b"#000000" in svg
    assert b"#ffffff" in svg


def test_receipt_qr_svg_data_uri_ignores_empty_payloads() -> None:
    assert svg_data_uri(None) is None
    assert svg_data_uri("") is None
