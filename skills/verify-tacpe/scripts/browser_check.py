"""Shared by the verify scripts: import this checkout, and stop early if no browser starts."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def require_browser(headless: bool) -> None:
    """Try the browsers the app tries (Chrome, Edge, Playwright's Chromium); exit 2 if none starts."""
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        print("Playwright is not installed. Run: uv sync")
        sys.exit(2)
    errors = []
    with sync_playwright() as p:
        for channel in ("chrome", "msedge", None):
            try:
                p.chromium.launch(headless=headless, channel=channel).close()
                return
            except Error as e:
                errors.append(f"{channel or 'chromium'}: {str(e).splitlines()[0]}")
    print("No browser could start. Run: uv run playwright install chromium")
    print("\n".join(errors))
    sys.exit(2)
