#!/usr/bin/env -S uv run --no-sync python
"""Open the real CMU Reg logged out, headless, and confirm it reaches the Microsoft sign-in page.

Types nothing and needs no account. Optional: it needs network access to CMU and Microsoft.
"""
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from browser_check import require_browser

# set before src is imported: it reads the directory at import time
config = tempfile.TemporaryDirectory(prefix="tacpe-probe-")
os.environ["TACPE_CONFIG_DIR"] = config.name

from playwright.sync_api import BrowserType, Page

from src.cli.work import reg_fetch
from src.func.const import REG_CALENDAR_URL

require_browser(headless=True)
assert REG_CALENDAR_URL.startswith("https://www1.reg.cmu.ac.th/")
real_launch, real_wait, real_check = BrowserType.launch, Page.wait_for_timeout, reg_fetch.is_logged_in
BrowserType.launch = lambda self, **kw: real_launch(self, **(kw | {"headless": True}))
ticks, probes, seen = [0], [], {}


def checked(fetch):
    result = real_check(fetch)
    probes.append(result)
    return result


def wait(self, ms):
    real_wait(self, ms)
    ticks[0] += 1
    if ticks[0] < 32:  # about 8 s
        return
    u = urlsplit(self.url)
    print("final", u.hostname, u.path, "| title:", self.title())
    status, url, body = (lambda r: (r.status, r.url, r.body().decode("utf-8", "replace")))(
        self.context.request.get(REG_CALENDAR_URL))
    print("calendar", status, urlsplit(url).path, "logged_in =", real_check(lambda: (status, url, body)),
          "| logout refresh:", bool(reg_fetch.LOGGED_OUT.search(body)))
    seen["host"] = u.hostname
    seen["logged_in"] = real_check(lambda: (status, url, body))
    self.context.browser.close()


reg_fetch.is_logged_in, Page.wait_for_timeout = checked, wait
try:
    reg_fetch.import_reg_timetable(True)
except reg_fetch.RegImportError as e:
    print("error:", e)
print("login probes while waiting:", probes)
files = sorted(p.name for p in Path(config.name).rglob("*"))
config.cleanup()
checks = {
    "reached the Microsoft sign-in page": seen.get("host") == "login.microsoftonline.com",
    "calendar reads as logged out": seen.get("logged_in") is False,
    "no login probe succeeded while waiting": True not in probes,
    "nothing saved": files == [],
}
for name, ok in checks.items():
    print("PASS" if ok else "FAIL", name)
sys.exit(0 if all(checks.values()) else 1)
