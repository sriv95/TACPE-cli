import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.cli import auth
from src.cli.work import reg_fetch, timetable
from src.cli.work.reg_fetch import RegImportError, import_reg_timetable, is_logged_in, is_reg_url
from src.func.const import REG_CALENDAR_URL
from tests.test_reg_timetable import page, row

LOGGED_OUT = '<meta http-equiv="refresh" content="0;URL=../../logout.php">'
OLD = {"name": "Old", "weekday": 0, "start": "08:00", "end": "09:00"}
NEW = {"name": "100001 Sample Course", "weekday": 2, "start": "10:00", "end": "11:00"}


class ImportRegTimetableTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cookie = Path(directory.name) / ".cookie"
        self.cookie.write_text("ta=1\n")
        for target, name, value in (
            (timetable, "TIMETABLE_FILE", Path(directory.name) / ".timetable"),
            (auth, "COOKIE_FILE", self.cookie),
            (reg_fetch, "console", mock.Mock()),
        ):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        timetable.save_timetable([OLD])

    def run_import(self, html, replace=False):
        return import_reg_timetable(replace, fetch=lambda: html)

    def test_merge_then_duplicates(self):
        self.assertEqual(self.run_import(page(row())), 1)
        self.assertEqual(self.run_import(page(row())), 0)
        self.assertEqual(timetable.load_timetable(), [OLD, NEW])
        self.assertEqual(self.cookie.read_text(), "ta=1\n")

    def test_replace(self):
        self.assertEqual(self.run_import(page(row()), replace=True), 1)
        self.assertEqual(timetable.load_timetable(), [NEW])

    def test_skipped_and_warnings_name_the_course(self):
        tba = row(code="100002", title="Later [b]", day="TBA", time="TBA")
        bad = row(code="100003", title="Odd", day="Xx")
        self.run_import(page(row(), tba, bad))
        printed = "\n".join(str(c.args[0]) for c in reg_fetch.console.print.call_args_list)
        self.assertIn("100002 Later [b]", printed)
        self.assertIn("100003 Odd", printed)

    def test_nothing_readable_keeps_timetable(self):
        cases = {
            LOGGED_OUT: "No course table",
            page(): "registration results",
            page('<tr><td colspan="12">no data</td></tr>'): "registration results",
            page(row(day="TBA", time="TBA")): "No class with",
        }
        for html, message in cases.items():
            for replace in (False, True):
                with self.subTest(message=message, replace=replace):
                    with self.assertRaisesRegex(RegImportError, message):
                        self.run_import(html, replace)
                    self.assertEqual(timetable.load_timetable(), [OLD])

    def test_failed_or_unfinished_fetch_keeps_timetable(self):
        for error in (RegImportError("closed"), KeyboardInterrupt()):
            with self.subTest(error=error):
                with self.assertRaises(type(error)):
                    import_reg_timetable(True, fetch=mock.Mock(side_effect=error))
                self.assertEqual(timetable.load_timetable(), [OLD])
                self.assertEqual(self.cookie.read_text(), "ta=1\n")


class LoginDetectionTest(unittest.TestCase):
    def test_logged_out_despite_status_200(self):
        for body in (LOGGED_OUT, "<META content='0;URL=../../logout.php' HTTP-EQUIV=Refresh>"):
            self.assertFalse(is_logged_in(lambda: (200, REG_CALENDAR_URL, body)))

    def test_calendar_page_is_logged_in(self):
        for body in (page(row()), "<p>no table</p>", '<a href="../../logout.php">Logout</a>'):
            self.assertTrue(is_logged_in(lambda: (200, REG_CALENDAR_URL, body)))

    def test_redirected_elsewhere_is_logged_out(self):
        self.assertFalse(is_logged_in(lambda: (200, "https://login.example/", "<form></form>")))

    def test_error_status_is_never_logged_in(self):
        with self.assertRaises(RegImportError):
            is_logged_in(lambda: (503, REG_CALENDAR_URL, ""))

    def test_reg_hosts(self):
        self.assertTrue(is_reg_url(REG_CALENDAR_URL))
        self.assertTrue(is_reg_url("https://www.reg.cmu.ac.th/x"))
        self.assertFalse(is_reg_url("https://login.microsoftonline.com/x"))
        self.assertFalse(is_reg_url("https://evilreg.cmu.ac.th.example/x"))


class TaLoginBrowserTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(auth, "open_site")  # no real request to the TA site
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_returns_captured_cookie(self):
        with mock.patch.object(auth, "with_browser", return_value="a=1"):
            self.assertEqual(auth.login_browser(), "a=1")

    def test_no_cookie_is_an_error(self):
        with mock.patch.object(auth, "with_browser", return_value=""):
            with self.assertRaisesRegex(RuntimeError, "No cookies"):
                auth.login_browser()


if __name__ == "__main__":
    unittest.main()
