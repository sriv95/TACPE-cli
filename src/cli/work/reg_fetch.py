"""Import class times from CMU Reg: log in through a browser window, read the calendar page.

The registration session lives only in that browser; nothing about it is saved.
"""

import re
from urllib.parse import urlsplit

from rich.console import Console

from src.cli.auth import window_closed, with_browser
from src.cli.work.reg_timetable import parse_reg_timetable
from src.cli.work.timetable import add_entries
from src.func.const import REG_CALENDAR_PATH, REG_CALENDAR_URL, REG_LOGIN_URL, REG_URL

console = Console()

CMU_REG_DOMAIN = "reg.cmu.ac.th"
# what the site serves without a login: status 200 and a meta refresh to logout.php
LOGGED_OUT = re.compile(r"""<meta\b(?=[^>]*http-equiv\s*=\s*["']?refresh)[^>]*logout\.php""", re.IGNORECASE)
NOT_CHANGED = "Timetable not changed."


class RegImportError(Exception):
    """Nothing was imported; the message says why."""


def is_reg_url(url: str) -> bool:
    """Whether a page is on a registration host (not the sign-in host or elsewhere).
    Input: url (str).
    """
    parts = urlsplit(url)
    host = parts.hostname or ""
    return (
        parts.netloc == urlsplit(REG_URL).netloc
        or host == CMU_REG_DOMAIN
        or host.endswith(f".{CMU_REG_DOMAIN}")
    )


def is_logged_in(fetch) -> bool:
    """Judge the login from one request for the calendar page. Status 200 alone proves nothing.
    Input: fetch (callable) - returns (status, final url, body).
    Output: (bool). Raises RegImportError on an error status.
    """
    status, url, body = fetch()
    if status >= 400:
        raise RegImportError(f"CMU Reg answered HTTP {status}.")
    return urlsplit(url).path == urlsplit(REG_CALENDAR_URL).path and not LOGGED_OUT.search(body)


def _wait_for_login(browser, context):
    """Block until a finished page load shows the user is logged in.
    Output: (Page) the page whose load confirmed it.
    """
    from playwright.sync_api import Error as PlaywrightError

    loaded = []  # pages with a finished load that is not checked yet

    def watch(page):
        page.on("load", lambda p: loaded.append(p))

    context.on("page", watch)
    closed_early = f"Browser closed before login finished. {NOT_CHANGED}"
    first = context.new_page()
    try:
        first.goto(REG_LOGIN_URL, wait_until="commit")
    except PlaywrightError:
        if window_closed(browser, first):
            raise RegImportError(closed_early) from None
        raise

    def fetch():
        # shares the browser's cookies and does not follow the meta refresh to logout.php
        response = context.request.get(REG_CALENDAR_URL)
        return response.status, response.url, response.body().decode("utf-8", "replace")

    while browser.is_connected() and context.pages:
        try:
            context.pages[0].wait_for_timeout(250)  # lets load events arrive
        except PlaywrightError:
            continue  # that tab was closed; the loop condition handles the last one
        # one request per finished load on a registration host; other tabs do not matter
        pages = [p for p in loaded if not p.is_closed() and is_reg_url(p.url)]
        loaded.clear()
        if not pages:
            continue
        page = pages[-1]
        try:
            if is_logged_in(fetch):
                return page
        except (PlaywrightError, RegImportError):
            console.print("[yellow]Could not check the login. Reload the page to try again.[/yellow]")
    raise RegImportError(closed_early)


def _read_calendar(browser) -> str:
    from playwright.sync_api import Error as PlaywrightError

    context = browser.new_context()
    page = _wait_for_login(browser, context)
    try:
        response = page.goto(REG_CALENDAR_URL)
        if response is not None and response.status >= 400:
            raise RegImportError(f"CMU Reg answered HTTP {response.status}. {NOT_CHANGED}")
        page.wait_for_load_state("networkidle")
        html = page.content()
    except PlaywrightError:
        if window_closed(browser, page):
            raise RegImportError(f"Browser closed before the timetable was read. {NOT_CHANGED}") from None
        raise
    browser.close()
    return html


def fetch_calendar_page() -> str:
    """Open the login window and return the calendar page HTML.
    Output: (str). Raises RegImportError if the window is closed or the site cannot be read.
    """
    try:
        from playwright.sync_api import Error as PlaywrightError
    except ImportError:
        PlaywrightError = ()  # noqa: N806 — with_browser reports the missing package

    try:
        return with_browser(_read_calendar, status="Log in to CMU Reg in the browser window")
    except PlaywrightError as e:
        if "closed" in str(e).lower():
            raise RegImportError(f"Browser closed before the timetable was read. {NOT_CHANGED}") from None
        raise RegImportError(f"Could not read CMU Reg: {str(e).splitlines()[0]}\n{NOT_CHANGED}") from None


def import_reg_timetable(replace: bool = False, fetch=fetch_calendar_page) -> int:
    """Fetch the class timetable and save it; reports skipped courses and warnings.
    Input: replace (bool) - overwrite instead of merging, fetch (callable) - returns the page HTML.
    Output: (int) entries added. Raises RegImportError when nothing is saved.
    """
    try:
        html = fetch()
    except KeyboardInterrupt:
        console.print(f"\n[yellow]Login not finished. {NOT_CHANGED}[/yellow]")
        raise

    result = parse_reg_timetable(html)
    for name in result.skipped:
        console.print(f"Skipped (TBA, no fixed time): {name}", style="yellow", markup=False)
    for warning in result.warnings:
        console.print(f"Warning: {warning}", style="yellow", markup=False)

    if not result.has_table:
        raise RegImportError(f"No course table on the calendar page. {NOT_CHANGED}")
    if not result.entries:
        reason = (
            "No class with a readable, fixed time."
            if result.skipped or result.warnings
            else "No classes listed. They appear only after registration results are finalised."
        )
        raise RegImportError(f"{reason} {NOT_CHANGED}")

    added = add_entries(result.entries, replace)
    console.print(f"[bold green]Imported {added} entries from CMU Reg.[/bold green]")
    return added
