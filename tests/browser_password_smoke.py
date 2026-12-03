"""Run in the Login browser container with the Action checkout mounted at /checkout.

Run as root with argument 'worker', or as the unprivileged browser user with
argument 'local'. Chromium serves all page requests from this in-memory fixture.
"""
import asyncio
import base64
import runpy
import sys
from pathlib import Path
from urllib.parse import parse_qs

runpy.run_path(str(Path(__file__).with_name("conftest.py")))
from custom_components.action_eu_discounter.infrastructure.browser_login import BrowserLogin

LOGIN = "https://www.action.com/de-de/anmelden/"
EMAIL = "test@example.invalid"
PASSWORD = "fixture-only"
FORM = b"""<form method="post"><input type=email name=email required>
<input type=password name=password required><button>Einloggen</button></form>"""


class Fixture:
    """Respond to Chrome's Fetch interception before each navigation can leave the tab."""

    def __init__(self, socket, session):
        self.socket = socket
        self.session = session
        self.submissions = 0

    def __getattr__(self, name):
        return getattr(self.socket, name)

    async def receive_json(self):
        message = await self.socket.receive_json()
        if message.get("method") != "Fetch.requestPaused":
            return message
        params = message["params"]
        request = params["request"]
        headers = [{"name": "Content-Type", "value": "text/html"}]
        body = FORM
        if request["url"] == LOGIN and request["method"] == "POST":
            assert parse_qs(request["postData"]) == {"email": [EMAIL], "password": [PASSWORD]}
            self.submissions += 1
            headers.append({"name": "Set-Cookie", "value": "receipt=fixture; Path=/api; Secure; HttpOnly"})
            body = b"<h1>Signed in</h1>"
        await self.socket.send_json({"id": 100000, "method": "Fetch.fulfillRequest",
            "sessionId": self.session, "params": {"requestId": params["requestId"],
            "responseCode": 200, "responseHeaders": headers, "body": base64.b64encode(body).decode()}})
        return message


async def run(mode):
    if mode == "worker":
        browser = await BrowserLogin.worker("1" * 32, "about:blank")
    elif mode == "local":
        browser = await BrowserLogin.local("/usr/bin/chromium", "about:blank")
    else:
        raise ValueError("Choose local or worker")
    try:
        version = await browser._command("Browser.getVersion", {})
        target = browser._target_session
        fixture = Fixture(browser._socket, target)
        browser._socket = fixture
        await browser._command("Fetch.enable", {"patterns": [{"urlPattern": "*"}]}, target)
        await browser._command("Page.navigate", {"url": "https://www.action.com/de-de/other/"}, target)
        assert not await browser.submit_password(LOGIN, EMAIL, PASSWORD)
        assert fixture.submissions == 0
        await browser._command("Page.navigate", {"url": LOGIN}, target)
        assert await browser.submit_password(LOGIN, EMAIL, PASSWORD)
        for _ in range(25):
            if "receipt=fixture" in await browser.receipt_cookies():
                break
            await asyncio.sleep(.2)
        else:
            raise AssertionError("Receipt-scoped HttpOnly session missing")
        assert fixture.submissions == 1
        print(version["product"], mode, "passed: localized form, one submission, receipt cookie")
    finally:
        await browser.close()


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
