"""Parse the CMU registration calendar page into timetable entries (class times only)."""

import re
from html.parser import HTMLParser
from typing import NamedTuple

from src.cli.work.timetable import WEEKDAYS, parse_timetable_rows

# Only We, TuF, MTh, Mo and TBA were seen on the real page; the other codes are assumed.
DAY_CODES = {"Mo": 0, "M": 0, "Tu": 1, "We": 2, "W": 2, "Th": 3, "Fr": 4, "F": 4, "Sa": 5, "Su": 6}
DAY_CODE = re.compile("|".join(sorted(DAY_CODES, key=len, reverse=True)))
TIME_RANGE = re.compile(r"(\d\d)(\d\d)-(\d\d)(\d\d)")


class RegTimetable(NamedTuple):
    entries: list[dict]  # name/weekday/start/end, as saved by timetable.py
    skipped: list[str]  # names of TBA courses (no fixed time)
    warnings: list[str]
    has_table: bool  # False: logged out or some other page


class _CourseRows(HTMLParser):
    """Collect the cell texts of table.cal-course-table rows, outside thead/tfoot."""

    def __init__(self) -> None:
        super().__init__()
        self.has_table = False
        self.rows: list[list[str]] = []
        self._depth = 0  # table nesting, 0 = outside the course table
        self._skip = False
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            if self._depth or "cal-course-table" in (dict(attrs).get("class") or "").split():
                self.has_table = True
                self._depth += 1
        elif not self._depth:
            return
        elif tag in ("thead", "tfoot"):
            self._skip = True
        elif tag == "tbody":
            self._skip = False
        elif tag == "tr":
            self._end_row()
            if not self._skip:
                self._row = []
        elif tag == "td":
            self._end_cell()
            if self._row is not None:
                self._cell = []
        elif tag in ("br", "div"):
            self._break()

    def handle_endtag(self, tag):
        if not self._depth:
            return
        if tag == "table":
            self._end_row()
            self._depth -= 1
            self._skip = False
        elif tag in ("thead", "tfoot"):
            self._end_row()
            self._skip = False
        elif tag == "tr":
            self._end_row()
        elif tag == "td":
            self._end_cell()
        elif tag == "div":
            self._break()

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def _break(self):
        if self._cell is not None:
            self._cell.append(" ")

    def _end_cell(self):
        if self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None

    def _end_row(self):
        self._end_cell()
        if self._row:
            self.rows.append(self._row)
        self._row = None


def _weekdays(code: str) -> list[int] | None:
    """Split a joined day code ("TuF") into weekdays, None if any part is unknown."""
    parts = DAY_CODE.findall(code)
    return [DAY_CODES[p] for p in parts] if parts and "".join(parts) == code else None


def parse_reg_timetable(html: str) -> RegTimetable:
    """Parse the calendar page. Never raises on an unexpected page.
    Input: html (str).
    Output: (RegTimetable).
    """
    page = _CourseRows()
    page.feed(html)
    page.close()

    entries, skipped, warnings = [], [], []
    name = ""
    for cells in page.rows:
        if len(cells) == 1:  # a message spanning the table, e.g. "no data"
            continue
        continuation = not any(cells[:2])
        if not continuation:
            name = " ".join(cells[1:3]).strip()
        label = name or "unnamed row"
        if len(cells) < 9:
            warnings.append(f"{label}: unknown row layout, not imported")
            continue
        days, times = cells[7].split(), cells[8].split()
        if continuation:
            if not days and not times:
                continue
            if not name:
                warnings.append("Class time without a course, not imported")
                continue
        if not days or len(days) != len(times):
            warnings.append(f"{label}: unknown day/time '{cells[7]}' / '{cells[8]}', not imported")
            continue

        for day, time in zip(days, times):
            if time == "0000-0000" or (day, time) == ("TBA", "TBA"):
                if label not in skipped:
                    skipped.append(label)
                continue
            weekdays = _weekdays(day)
            if weekdays is None:
                warnings.append(f"{label}: unknown day '{day}', not imported")
                continue
            m = TIME_RANGE.fullmatch(time)
            rows = [
                {"name": label, "day": WEEKDAYS[w], "startTime": f"{m[1]}:{m[2]}", "endTime": f"{m[3]}:{m[4]}"}
                for w in weekdays
            ] if m else []
            new, errors = parse_timetable_rows(rows)
            if errors or not new:
                warnings.append(f"{label}: unknown time '{time}', not imported")
                continue
            entries.extend(e for e in new if e not in entries)

    return RegTimetable(entries, skipped, warnings, page.has_table)
