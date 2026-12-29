#!/usr/bin/env -S uv run --no-sync python
"""Fake CMU Reg plus a scripted headed-browser run of `tacpe timetable fetch`.

usage: fetch_fake.py            (runs all 10 checks)
       fetch_fake.py --doctor   (read-only: checkout and browser are usable)
       fetch_fake.py --child <action>   (internal: one tacpe run with scripted clicks)
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from browser_check import ROOT, require_browser

CAL = "/registrationoffice/student/calendar_exam/"
LANDING = "/registrationoffice/student/process.php"


def child(action):
    """Run tacpe with a script stepping the browser from inside its wait loop."""
    from playwright.sync_api import Page

    real_wait = Page.wait_for_timeout
    ticks = {}

    def wait(self, ms):
        real_wait(self, ms)
        for page in list(self.context.pages):
            url = page.url
            ticks[url] = ticks.get(url, 0) + 1
            if ticks[url] != 6:  # linger on every page so a wrong probe would show up
                continue
            if "/signin" in url:
                if action == "close":
                    for p in list(page.context.pages):
                        p.close()
                    return
                if action == "sigint":
                    os.killpg(0, signal.SIGINT)
                    return
                if action == "unrelated":
                    page.context.new_page().goto(os.environ["FAKE_UNRELATED_URL"])
                page.click("#newtab" if action == "newtab" else "#signin", no_wait_after=True)
        if sum(ticks.values()) > 200:
            raise SystemExit("script: stuck")

    Page.wait_for_timeout = wait
    if action == "ta":
        from src.cli.auth import login_browser
        print("TA-COOKIE", login_browser())
        return
    from src.main import main
    sys.argv = ["tacpe", "timetable", "fetch"] + (["--replace"] if action == "replace" else [])
    main()


def serve():
    state = {"mode": "full", "log": []}

    def course(no, title, day, time):
        cells = ["1", no, title, "001", "000", "3.00", "0.00", day, time, "P", "", ""]
        return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, body="", status=200, headers=()):
            self.send_response(status)
            for k, v in headers:
                self.send_header(k, v)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self):
            path = self.path.split("?")[0]
            cookie = self.headers.get("Cookie") or ""
            state["log"].append((self.server.server_port, path, "signed=1" in cookie))
            if self.server.server_port == signin:
                back = f"http://localhost:{reg}/callback"
                return self.send(f'<a id="signin" href="{back}">Sign in</a> <a id="newtab" target="_blank" href="{back}">New tab</a>')
            if self.server.server_port == other:
                return self.send("<p>unrelated page</p>")
            if path == "/reg-authen/authen.php":
                state["entry"] = self.path
                return self.send(status=302, headers=[("Location", f"http://localhost:{signin}/signin")])
            if path == LANDING:
                return self.send("<p>student landing</p>")
            if path == CAL:
                if "signed=1" not in cookie:
                    return self.send('<meta http-equiv="refresh" content="0;URL=../../logout.php">')
                rows = "" if state["mode"] == "empty" else (
                    course("900001", "Made Up Studies", "MTh", "0930-1100")
                    + course("900002", "Imaginary Lab", "TuF", "1300-1430")
                    + course("900003", "Later Project", "TBA", "TBA")
                )
                return self.send(f'<table class="cal-course-table"><tbody>{rows}</tbody></table>')
            if path == "/registrationoffice/logout.php":
                return self.send(status=302, headers=[("Location", "/bye"), ("Set-Cookie", "signed=; Max-Age=0; Path=/")])
            if path == "/bye":
                return self.send("<p>logged out</p>")
            if path == "/callback":
                return self.send(status=302, headers=[("Location", LANDING), ("Set-Cookie", "signed=1; Path=/")])
            if path == "/":
                return self.send(status=302, headers=[("Location", "/cmuEntraIDCallback")])
            if path == "/cmuEntraIDCallback":
                return self.send("ok", headers=[("Set-Cookie", "ta=fake; Path=/")])
            self.send("not found", 404)

    servers = [ThreadingHTTPServer(("localhost", 0), Handler) for _ in range(3)]
    reg, signin, other = (s.server_port for s in servers)
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return state, reg, signin, other


def main(work):
    state, reg, signin, other = serve()
    config = work / "config"
    config.mkdir()
    old = [{"name": "Old Entry", "weekday": 5, "start": "08:00", "end": "09:00"}]
    saved = config / ".timetable"
    saved.write_text(json.dumps(old))
    (config / ".cookie").write_text("ta=keep\n")
    env = os.environ | {
        "TACPE_CONFIG_DIR": str(config), "TACPE_REG_URL": f"http://localhost:{reg}",
        "TACPE_BASE_URL": f"http://localhost:{reg}", "PYTHONPATH": str(ROOT), "COLUMNS": "200",
        "FAKE_UNRELATED_URL": f"http://localhost:{other}/elsewhere",
    }
    entry = lambda name, day, s, e: {"name": name, "weekday": day, "start": s, "end": e}
    new = [
        entry("900001 Made Up Studies", 0, "09:30", "11:00"), entry("900001 Made Up Studies", 3, "09:30", "11:00"),
        entry("900002 Imaginary Lab", 1, "13:00", "14:30"), entry("900002 Imaginary Lab", 4, "13:00", "14:30"),
    ]
    cases = [  # action, server mode, exit, expected saved, expected output
        ("merge", "full", 0, old + new, ["Imported 4", "Skipped (TBA, no fixed time): 900003 Later Project"]),
        ("merge", "full", 0, old + new, ["Imported 0"]),
        ("replace", "full", 0, new, ["Imported 4"]),
        ("newtab", "full", 0, new, ["Imported 0"]),
        ("unrelated", "full", 0, new, ["Imported 0"]),
        ("close", "full", 1, new, ["Browser closed before login finished. Timetable not changed."]),
        ("sigint", "full", 130, new, ["Login not finished. Timetable not changed."]),
        ("replace", "empty", 1, new, ["registration results are finalised. Timetable not changed."]),
        ("ta", "full", 0, new, ["TA-COOKIE ta=fake"]),
    ]
    failed = 0
    for action, mode, code, expected, outputs in cases:
        state["mode"] = mode
        state["log"].clear()
        state["entry"] = None
        try:
            r = subprocess.run(
                [sys.executable, __file__, "--child", action], env=env, cwd=config.parent,
                capture_output=True, text=True, timeout=60, start_new_session=True,
            )
            rc, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired as e:
            rc, out = "timeout", str(e.stdout) + str(e.stderr)
        problems = []
        if rc != code:
            problems.append(f"exit {rc} != {code}")
        if json.loads(saved.read_text()) != expected:
            problems.append("saved file differs")
        problems += [f"missing output {o!r}" for o in outputs if o not in " ".join(out.split())]
        # no calendar request between reaching the sign-in page and the callback
        paths = [p for _, p, _ in state["log"]]
        if "/signin" in paths:
            a = paths.index("/signin")
            b = paths.index("/callback") if "/callback" in paths else len(paths)
            if CAL in paths[a:b]:
                problems.append("probed during sign-in")
        entry_url = f"/reg-authen/authen.php?login=http://localhost:{reg}{LANDING}"
        if action != "ta" and state["entry"] != entry_url:
            problems.append(f"login entry {state['entry']!r}")
        print(("FAIL" if problems else "PASS"), action, mode, problems or "")
        if problems:
            failed += 1
            print(out[-2000:], state["log"][-20:])
    files = sorted(p.name for p in config.rglob("*"))
    clean = files == [".cookie", ".timetable"] and (config / ".cookie").read_text() == "ta=keep\n"
    print("PASS" if clean else "FAIL", "config dir", files)
    sys.exit(1 if failed or not clean else 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        child(sys.argv[2])
    elif sys.argv[1:] == ["--doctor"]:
        require_browser(headless=False)
        print("OK checkout", ROOT)
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        require_browser(headless=False)
        with tempfile.TemporaryDirectory(prefix="tacpe-verify-") as work:
            main(Path(work))
