# TACPE CLI

CLI that adds TA work entries into the CPE TA site, single or in bulk from a CSV

## Prerequisite

- Python >=3.14
- [uv](https://docs.astral.sh/uv/)

## Installation

### Quick install

macOS/Linux:
```bash
curl -LsSf https://raw.githubusercontent.com/sriv95/TACPE-cli/main/scripts/install.sh | sh
```

Windows (PowerShell):
```powershell
irm https://raw.githubusercontent.com/sriv95/TACPE-cli/main/scripts/install.ps1 | iex
```

### Manual (uv required) if Quick install not work
```bash
uv tool install git+https://github.com/sriv95/TACPE-cli
```

Force Update: `uv tool upgrade tacpe`

Uninstall: `uv tool uninstall tacpe`.

## Usage

```bash
tacpe
```

1. **Login** - on first run, choose how to authenticate:
   - **Browser login**: opens a browser window, log in with your CMU account
   - **Manual paste**: log into the site yourself, open DevTools → Network tab, copy the `Cookie` header from any request, paste it in.

   The cookie is cached in `~/.tacpe/.cookie` (override dir with `TACPE_CONFIG_DIR`) and reused on future runs until it expires.

2. **Select course** - pick course/section you're a TA for from academic term/year

3. **Works menu**:
   - View/Edit/Delete existing work entries for the course
   - **Add works**:
     - **Add a work** - enter a date, then task/start/end time.
     - **Add bulk works (.csv)** - import a CSV file
     - **Auto Find Slot** - given a date, work hours, and task, finds start times, then lets you pick one.
     - **Auto Find Slot (bulk .csv)** - from a CSV of multiple entries.

### Bulk CSV format

Required columns (extra columns are ignored):

| column      | format                                              |
|-------------|------------------------------------------------------|
| `date`      | `YYYY-MM-DD` or `DDMonYYYY` (e.g. `04Aug2026`)        |
| `startTime` | `HH:MM`, `HHMM`, `H`, or `H.mm` (minutes must be `00` or `30`) |
| `endTime`   | same as `startTime`, at least 1 hour after `startTime` |
| `work` or `task` | task description                                 |

Example:

```csv
date,startTime,endTime,work
2026-07-04,10:00,14:00,Grading Assignment 1
```

### Auto Find Slot (bulk) CSV format

Required columns (extra columns are ignored):

| column      | format                                              |
|-------------|------------------------------------------------------|
| `date`      | `YYYY-MM-DD` or `DDMonYYYY` (e.g. `04Aug2026`)        |
| `workHour`  | hours as a number, multiple of `0.5` (e.g. `2`, `2.5`), or `HH:mm[:ss]` (e.g. `1:30`) |
| `work` or `task` | task description                                 |
| `startTime` | (optional) earliest start time, `HH:MM`/`HHMM`/`H`/`H.mm` - the slot is placed at the next free time at/after it; blank to skip |

Example:

```csv
date,workHour,work,startTime
2026-07-04,3,Grading Assignment 1,
```

### Enrolled Course Time Table

First run of Auto Find Slot offers to edit your weekly course schedule (`~/.tacpe/.timetable`) - name, day of week, start/end time - used to avoid scheduling TA work over your classes. Import/export it as CSV (`name,day,startTime,endTime`) from the Edit Time Table menu or `tacpe timetable import|export --file <path>`. Wipe it with **Clear All** or `tacpe timetable clear`.

**Import from CMU Reg** (Edit Time Table menu, or `tacpe timetable fetch [--replace]`) opens a browser window where you log in to the CMU registration site, then saves your enrolled class times (no exams). It merges and skips duplicates unless you choose to replace (`--replace`). Courses with no fixed time (TBA) are skipped and named, and unreadable days or times produce a warning. The site lists classes only after registration results are finalised. If login is not finished, the fetch fails or no classes are found, your timetable stays unchanged. This login is separate from the TA site login and is not saved, so each fetch asks again.

## Agent Skill

Let your AI agent (Claude Code, Codex, OpenCode, ...) drive `tacpe` for you:

```bash
npx skills add sriv95/TACPE-cli
```

## Development

See more [src/README.md](src/README.md)
