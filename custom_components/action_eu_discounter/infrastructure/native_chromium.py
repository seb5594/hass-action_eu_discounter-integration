"""Private Chromium DevTools pipe for an installed browser on a Linux Core host."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import sys
import tempfile
from contextlib import suppress


def chromium_path() -> str | None:
    if sys.platform != "linux":
        return None
    return shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")


class ChromiumPipe:
    """A single disposable process. The debugging pipe has no listening TCP port."""

    def __init__(self, process, profile):
        self.process = process
        self.profile = profile
        self.closed = False

    @classmethod
    async def open(cls, executable):
        profile = await asyncio.to_thread(tempfile.mkdtemp, prefix="action-login-")
        try:
            identity = {}
            if os.geteuid() == 0:
                import pwd

                account = await asyncio.to_thread(pwd.getpwnam, "nobody")
                await asyncio.to_thread(os.chown, profile, account.pw_uid, account.pw_gid)
                identity = {"user": account.pw_uid, "group": account.pw_gid, "extra_groups": []}
            # Chromium uses fds 3 and 4 for CDP. Arguments never enter shell source.
            process = await asyncio.create_subprocess_exec(
                "/bin/sh", "-c", 'exec "$@" 3<&0 4>&1 </dev/null >/dev/null', "action-login",
                executable, "--remote-debugging-pipe", "--headless", "--no-first-run",
                "--disable-dev-shm-usage", "--disable-sync", "--disable-background-networking",
                f"--user-data-dir={profile}", "about:blank",
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL, limit=2**20, start_new_session=True,
                env={"PATH": os.defpath, "HOME": profile, "LANG": "C.UTF-8"}, **identity,
            )
        except BaseException:
            await asyncio.to_thread(shutil.rmtree, profile)
            raise
        return cls(process, profile)

    async def send_json(self, payload):
        self.process.stdin.write(json.dumps(payload).encode() + b"\0")
        await self.process.stdin.drain()

    async def receive_json(self):
        message = await self.process.stdout.readuntil(b"\0")
        return json.loads(message[:-1])

    async def close(self):
        if self.closed:
            return
        self.closed = True
        with suppress(ProcessLookupError):
            os.killpg(self.process.pid, signal.SIGKILL)
        await self.process.wait()
        await asyncio.to_thread(shutil.rmtree, self.profile, True)
