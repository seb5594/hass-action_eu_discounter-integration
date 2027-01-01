"""Generate private receipt QR codes locally for Home Assistant's frontend."""

from __future__ import annotations

import base64
from io import BytesIO

try:
    import qrcode
    from qrcode.image.svg import SvgPathImage
    _QR_AVAILABLE = True
except ImportError:
    _QR_AVAILABLE = False


def svg_data_uri(payload: str | None) -> str | None:
    """Return a self-contained black-on-white QR SVG data URI for a receipt payload."""
    if not payload or not _QR_AVAILABLE:
        return None

    code = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    code.add_data(payload)
    code.make(fit=True)
    image = code.make_image(
        image_factory=SvgPathImage,
        fill_color="#000000",
        back_color="#ffffff",
    )
    output = BytesIO()
    image.save(output)
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
