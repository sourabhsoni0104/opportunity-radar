import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
import board  # noqa: E402
import send_reminders as reminders  # noqa: E402
import update_opportunities as update  # noqa: E402


def entry(id="a", **over):
    return {"id": id, "section": "tech", "title": "T", "org": "O", "deadline": None, "confirmed": True, "url": "https://x.y", "note": "", **over}


def listing(**over):
    return {"active": True, "is_visible": True, "title": "SWE Intern", "company_name": "Acme", "url": "https://a.b", "category": "Software",
            "terms": ["Summer 2027"], "degrees": ["Bachelor's"], "locations": ["NYC"], "date_posted": 1797984000, **over}


class RealData(unittest.TestCase):
    def test_the_files_in_this_repo_are_valid(self):
        self.assertGreater(len(board.load(board.CURATED)), 50)
        board.load(board.BOARD)


class Checks(unittest.TestCase):
    def test_reports_every_problem_at_once(self):
        with self.assertRaises(board.DataError) as caught:
            board.check([entry(), entry(), entry("b", deadline="15 March"), entry("c", url="javascript:alert(1)"), entry("d", section="x")])
        self.assertEqual(len(str(caught.exception).splitlines()), 4)

    def test_syntax_error_names_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "curated.json"
            path.write_text('[\n{"id": "a"}\n{"id": "b"}]')
            with self.assertRaisesRegex(board.DataError, "line 3"):
                board.load(path)


class Update(unittest.TestCase):
    def run_in(self, curated, previous, listings):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        (root / "curated.json").write_text(curated)
        (root / "opportunities.json").write_text(json.dumps(previous))
        with mock.patch.multiple(board, ROOT=root, CURATED=root / "curated.json", BOARD=root / "opportunities.json"), \
                mock.patch.object(update, "fetch_listings", return_value=listings), mock.patch("builtins.print"):
            code = update.main()
        return code, [o["id"] for o in json.loads((root / "opportunities.json").read_text())]

    def test_broken_hand_edit_keeps_the_board_and_fails_loudly(self):
        code, ids = self.run_in("[{oops", [entry("old"), entry("scr-x")], [listing()])
        self.assertEqual((code, ids), (1, ["old", "scr-acme-swe-intern"]))

    def test_tracker_outage_keeps_scraped_listings(self):
        self.assertEqual(self.run_in(json.dumps([entry("new")]), [entry("old"), entry("scr-x")], []), (0, ["new", "scr-x"]))

    def test_convert_filters_and_puts_india_first(self):
        out = update.convert([
            listing(), listing(), listing(title="Remote", locations=["Remote"]), listing(title="US remote", locations=["Remote in USA"]),
            listing(title="Blr", locations=["Bengaluru, Karnataka, India"], date_posted=1), listing(title="Indy", locations=["Indianapolis, IN"]),
            listing(title="Q", category="Quant"), listing(title="PhD", degrees=["PhD"]), listing(title="Fall", terms=["Fall 2027"]),
            listing(title="Shut", active=False), listing(title="HW", category="Hardware"), listing(title="Bad", url="javascript:x")])
        self.assertEqual([o["title"].split(" —")[0] for o in out], ["Blr", "Remote", "SWE Intern", "US remote", "Indy", "Q"])
        self.assertEqual(out[-1]["section"], "quant")
        board.check(out)

    def test_calendar_lines_are_escaped_and_short(self):
        ics = update.calendar([entry(title="A, b; ₹" * 30, deadline="2027-02-28"), entry("r")], datetime(2027, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(ics.count("BEGIN:VEVENT"), 1)
        self.assertIn("DTEND;VALUE=DATE:20270301", ics)
        self.assertIn("A\\, b\\;", ics)
        self.assertTrue(all(len(line.encode()) <= 75 for line in ics.split("\r\n")))


class Reminders(unittest.TestCase):
    now = datetime(2027, 3, 10, 3, 30, tzinfo=timezone.utc)  # 9 AM in India

    def ids(self, morning):
        data = [entry("today", deadline="2027-03-10"), entry("soon", deadline="2027-03-14"), entry("later", deadline="2027-03-20"),
                entry("gone", deadline="2027-03-09"), entry("rolling")]
        return [[o["id"] for _, o in part] for part in reminders.due(data, morning, self.now)]

    def test_schedule(self):
        self.assertEqual(self.ids(True), [["today"], ["soon"]])
        self.assertEqual(self.ids(False), [["today"], []])

    def test_estimated_dates_are_marked(self):
        _, body = reminders.compose([(5, entry(confirmed=False))], [], "")
        self.assertIn("estimated date", body)


if __name__ == "__main__":
    unittest.main()
