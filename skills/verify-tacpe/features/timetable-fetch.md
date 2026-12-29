# Timetable fetch

The user runs `tacpe timetable fetch`, logs in to CMU Reg in a browser window, and the app saves the class times to `.timetable` in the config directory. It merges with the saved entries and skips duplicates. `--replace` overwrites them.

## Sub-features

- `merge` adds new entries, keeps old ones and reports skipped TBA courses.
- `merge-again` imports 0 entries on a second run.
- `replace` overwrites the saved entries.
- `new-tab` completes a login that happens in a new tab.
- `unrelated-tab` ignores a tab on another host.
- `closed` exits 1 and leaves the file unchanged when the user closes the browser.
- `interrupted` exits 130 and leaves the file unchanged on Ctrl+C.
- `empty` exits 1 and leaves the file unchanged when the page lists no classes.
- `ta-login` checks that the TA site browser login, which shares the browser code, still returns a cookie.
- `clean-config` checks that nothing about the registration session is saved.

## How to get to it (user POV)

- `tacpe timetable fetch`
- `tacpe timetable fetch --replace`
- The timetable menu inside the interactive app. The script does not drive this entry point.

## Driving it with Playwright

Preconditions: the baseline in [README.md](README.md).

- **Run the checks.** `uv run --no-sync python skills/verify-tacpe/scripts/fetch_fake.py`. Each case runs `tacpe` in a child process, clicks the fake sign-in page, and compares the exit code, the output, the saved `.timetable` and the requests to the fake site.
- **Proof.** Keep the output and the exit code. 10 `PASS` lines and exit 0.

## Gotchas

- The cases run in order and each one starts from the file the previous one left. An early failure can cause later ones.
- The script patches `Page.wait_for_timeout` to click from inside the app's wait loop. If the app stops calling it, every case times out after 60 seconds.
- The fake sign-in page is not the Microsoft one. Only the optional real-site probe checks that the login entry still leads there.
