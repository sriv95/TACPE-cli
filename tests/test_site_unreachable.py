"""Login must fail quickly and clearly when the TA site cannot be reached."""

import http.server
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from playwright.sync_api import Error as PlaywrightError

from src.cli import auth

ROOT = Path(__file__).resolve().parents[1]
# the CLI runs in a child process, so a hang fails the test instead of stopping the run
DEADLINE = 15
CLI = """
import sys
import src.cli.auth as auth
import src.main
auth.SITE_TIMEOUT = 1
auth.with_browser = lambda *a, **k: sys.exit("BROWSER OPENED")
src.main.check_update = lambda: None
sys.argv = ["tacpe", *sys.argv[1:]]
src.main.main()
"""


class Answer401(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(401)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


class UnreachableCliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Path(tmp.name)
        self.cookie = self.config / ".cookie"
        self.cookie.write_text("a=1\n")
        # accepts connections (kernel backlog) and never answers
        silent = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(silent.close)
        self.silent = f"127.0.0.1:{silent.getsockname()[1]}"
        with socket.create_server(("127.0.0.1", 0)) as closed:
            self.refused = f"127.0.0.1:{closed.getsockname()[1]}"

    def run_cli(self, host, *args, stdin=""):
        env = os.environ | {"TACPE_BASE_URL": f"http://{host}", "TACPE_CONFIG_DIR": str(self.config),
                            "NO_PROXY": "*", "COLUMNS": "200"}
        try:
            return subprocess.run([sys.executable, "-c", CLI, *args], cwd=ROOT, env=env, input=stdin,
                                  capture_output=True, text=True, timeout=DEADLINE)
        except subprocess.TimeoutExpired:
            self.fail(f"`tacpe {' '.join(args)}` still running after {DEADLINE} s")

    def assert_clean_failure(self, result, host):
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn(f"Cannot reach {host}", output)
        self.assertIn("CMU network or VPN", output)
        for unwanted in ("Traceback", "invalid", "Fatal error", "BROWSER OPENED", "How do you want"):
            self.assertNotIn(unwanted, output)
        self.assertEqual(self.cookie.read_text(), "a=1\n")

    def test_saved_cookie_no_answer(self):
        for args in ((), ("courses",)):
            with self.subTest(args=args):
                self.assert_clean_failure(self.run_cli(self.silent, *args), self.silent)

    def test_saved_cookie_refused(self):
        self.assert_clean_failure(self.run_cli(self.refused, "courses"), self.refused)

    def test_browser_login_no_window(self):
        for host in (self.silent, self.refused):
            with self.subTest(host=host):
                self.assert_clean_failure(self.run_cli(host, "login", "browser"), host)


class FirstPageLoadTest(unittest.TestCase):
    def setUp(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer401)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        patcher = mock.patch.object(auth, "BASE_URL", f"http://127.0.0.1:{server.server_port}")
        patcher.start()
        self.addCleanup(patcher.stop)

    def login(self, closed):
        """Browser login where the first page load is aborted; `closed` is the page state afterwards."""
        browser = mock.Mock()
        browser.is_connected.return_value = True
        page = browser.new_context.return_value.new_page.return_value
        page.goto.side_effect = PlaywrightError("Page.goto: net::ERR_ABORTED; maybe frame was detached?")
        # as in Chromium: the page reports closed only once events are processed after the load error
        page.is_closed.return_value = False
        page.wait_for_timeout.side_effect = lambda ms: setattr(page.is_closed, "return_value", closed)
        with mock.patch.object(auth, "with_browser", side_effect=lambda session: session(browser)):
            auth.login_prompt("browser")

    def test_window_closed(self):
        try:
            self.login(closed=True)
        except SystemExit as e:
            self.assertEqual(str(e), "Browser closed before login finished.")
        except PlaywrightError as e:
            self.fail(f"raw Playwright error: {e}")

    def test_window_still_open(self):
        with self.assertRaisesRegex(PlaywrightError, "ERR_ABORTED"):
            self.login(closed=False)


if __name__ == "__main__":
    unittest.main()
