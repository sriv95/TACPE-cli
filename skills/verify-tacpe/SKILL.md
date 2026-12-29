---
name: verify-tacpe
description: Proves that `tacpe timetable fetch` works by driving a real browser against a fake CMU registration site. For TACPE developers, after a change to the timetable import, the browser login or their settings.
metadata:
  internal: true
---

# Verify TACPE

TACPE is a command line app that opens a browser for login. This skill covers the timetable import. [features/README.md](features/README.md) lists what it does not cover.

All commands run from the repository root. They were run on macOS only. The fake-site script uses process groups, so it does not run on Windows. It needs a display, because the browser window is visible.

## Launch

```bash
uv sync
uv run playwright install chromium   # only if the doctor reports no browser
```

There is no server to start. The script starts the fake site on free local ports and creates a temporary `TACPE_CONFIG_DIR`, then removes it. It never reads or writes `~/.tacpe`.

## Doctor

```bash
uv run --no-sync python skills/verify-tacpe/scripts/fetch_fake.py --doctor
```

It prints `OK checkout <path>` and exits 0. The path must be the checkout you are testing. Exit 2 means no browser starts, and the message says what to run. A browser window opens for a moment.

## Drive

```bash
uv run --no-sync python skills/verify-tacpe/scripts/fetch_fake.py
```

The run passes when it prints 10 `PASS` lines and exits 0. A failed check prints `FAIL` with the reason, the app output and the last requests to the fake site, and the exit code is 1. Do not click in the browser windows while it runs. Run one browser job at a time.

Recipe and check list: [features/timetable-fetch.md](features/timetable-fetch.md).

## Real site (optional)

```bash
uv run --no-sync python skills/verify-tacpe/scripts/fetch_real_probe.py
```

This opens the real registration site logged out, headless. It passes when the browser reaches the Microsoft sign-in page and nothing is saved. It types no credentials, and you must not add any. It does not prove the import of a logged-in calendar page.

## Evidence

Save the output of a run to a file outside the repository, and record the exit code and `git rev-parse --short HEAD`. The output holds only made-up course data.

## Cleanup

Nothing to do after a normal run or Ctrl+C. The script removes its temporary directory, and the fake site stops with the script. If you kill the script, delete the leftover `tacpe-verify-*` directory in the system's temporary directory.
