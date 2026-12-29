import unittest

from src.cli.work.reg_timetable import parse_reg_timetable


def row(no="1", code="100001", title="Sample Course", day="We", time="1000-1100"):
    cells = [no, code, title, "001", "000", "3.00", "0.00", day, time, "P", "", "exam"]
    return "<tr>" + "".join(f'<td class="text-center">{c}</td>' for c in cells) + "</tr>"


def page(*rows, extra=""):
    return (
        '<table class="table cal-course-table"><thead><tr><th>No.</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody>"
        f"<tfoot><tr>{'<td>9</td>' * 12}</tr></tfoot></table>{extra}"
    )


def slots(result):
    return [(e["weekday"], e["start"], e["end"]) for e in result.entries]


class ParseRegTimetableTest(unittest.TestCase):
    def test_entry_format(self):
        result = parse_reg_timetable(page(row(day="We            ")))
        self.assertEqual(
            result.entries,
            [{"name": "100001 Sample Course", "weekday": 2, "start": "10:00", "end": "11:00"}],
        )
        self.assertEqual((result.skipped, result.warnings, result.has_table), ([], [], True))

    def test_day_codes(self):
        cases = {
            "Mo": [0], "M": [0], "Tu": [1], "We": [2], "W": [2], "Th": [3], "Fr": [4], "F": [4],
            "Sa": [5], "Su": [6], "TuF": [1, 4], "MTh": [0, 3], "MoWeFr": [0, 2, 4], "MWF": [0, 2, 4],
            "SaSu": [5, 6],
        }
        for code, weekdays in cases.items():
            with self.subTest(code):
                result = parse_reg_timetable(page(row(day=code)))
                self.assertEqual([s[0] for s in slots(result)], weekdays)

    def test_tba_skipped(self):
        result = parse_reg_timetable(page(row(day="TBA", time="0000-0000"), row("2", "100002")))
        self.assertEqual(result.skipped, ["100001 Sample Course"])
        self.assertEqual([e["name"] for e in result.entries], ["100002 Sample Course"])
        self.assertEqual(result.warnings, [])

    def test_tfoot_and_mobile_cards_ignored(self):
        cards = '<div class="card"><table><tr><td>x</td></tr></table><div>Mo 0800-0900</div></div>'
        result = parse_reg_timetable(page(row(), extra=cards))
        self.assertEqual((slots(result), result.warnings), ([(2, "10:00", "11:00")], []))

    def test_unknown_day_warns(self):
        for day in ("Xx", "MoX", "TBA"):
            with self.subTest(day):
                result = parse_reg_timetable(page(row(day=day)))
                self.assertEqual(result.entries, [])
                self.assertEqual(len(result.warnings), 1)
                self.assertIn("100001 Sample Course", result.warnings[0])

    def test_unknown_time_warns(self):
        for time in ("10-11", "1100-1000", "2500-2600", "1000-1060", "TBA", ""):
            with self.subTest(time):
                result = parse_reg_timetable(page(row(time=time)))
                self.assertEqual(result.entries, [])
                self.assertEqual(len(result.warnings), 1)
                self.assertIn("100001 Sample Course", result.warnings[0])

    def test_several_times_in_one_cell(self):
        for day, time in (
            ("Mo<br>Th", "0800-0900<br/>1300-1500"),
            ("<div>Mo</div><div>Th</div>", "<div>0800-0900</div><div>1300-1500</div>"),
            ("Mo\n Th", "0800-0900   1300-1500"),
        ):
            with self.subTest(day):
                result = parse_reg_timetable(page(row(day=day, time=time)))
                self.assertEqual(slots(result), [(0, "08:00", "09:00"), (3, "13:00", "15:00")])

    def test_count_mismatch_warns(self):
        result = parse_reg_timetable(page(row(day="Mo<br>Th")))
        self.assertEqual((result.entries, len(result.warnings)), ([], 1))

    def test_continuation_row(self):
        result = parse_reg_timetable(page(row(), row("", "", "", day="Fr", time="1300-1400")))
        self.assertEqual({e["name"] for e in result.entries}, {"100001 Sample Course"})
        self.assertEqual(slots(result), [(2, "10:00", "11:00"), (4, "13:00", "14:00")])

    def test_repeated_row_not_counted_twice(self):
        result = parse_reg_timetable(page(row(), row()))
        self.assertEqual(len(result.entries), 1)

    def test_short_row_warns(self):
        result = parse_reg_timetable(page(row(), "<tr><td>Fr</td><td></td></tr>"))
        self.assertEqual(len(result.warnings), 1)

    def test_nested_tags_and_entities_in_title(self):
        title = '<a href="#">Signals &amp;<br>Systems</a>&nbsp;<span>(Lab)</span>'
        result = parse_reg_timetable(page(row(title=title)))
        self.assertEqual(result.entries[0]["name"], "100001 Signals & Systems (Lab)")

    def test_empty_table(self):
        for html in (page(), page('<tr><td colspan="15">No data</td></tr>')):
            result = parse_reg_timetable(html)
            self.assertEqual((result.entries, result.warnings, result.has_table), ([], [], True))

    def test_logged_out_page(self):
        result = parse_reg_timetable('<meta http-equiv="refresh" content="0;URL=../../logout.php">')
        self.assertEqual((result.entries, result.has_table), ([], False))


if __name__ == "__main__":
    unittest.main()
