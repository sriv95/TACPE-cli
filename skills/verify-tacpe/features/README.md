# TACPE feature map

## Baseline preconditions

- `uv sync` has run and the doctor in [SKILL.md](../SKILL.md) prints `OK checkout` for this checkout.
- The script creates its own config directory and fake site. No seed data or account is needed.
- Never point a run at `~/.tacpe` or type real credentials.

## Driving conventions

- Start every recipe from the baseline.
- Run commands from the repository root, as written.
- The fake site and its data are in `scripts/fetch_fake.py`. All course data there is made up.

## Proof and skip reporting

- Proof is the command, its full output and its exit code, plus a check of the saved file.
- Name the feature id in the report.
- If a step cannot run, report the command and the missing precondition. The fake site does not stand in for the real site.

## Index

- [timetable-fetch](timetable-fetch.md): import class times from CMU Reg.

## Not covered

- TA site login, both browser and pasted cookie, except the one `ta-login` check.
- Course and section selection.
- Viewing, adding, editing, moving and deleting work entries.
- Bulk CSV import of work entries.
- Auto Find Slot, single and bulk.
- Timetable editing, CSV import and CSV export.
- The update check.
