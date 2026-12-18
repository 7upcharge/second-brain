import unittest

from app.ingestion.dates import as_of_date, find_date


class FindDateTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(find_date("Plan (19 Dec 2026)"), "2026-12-19")
        self.assertEqual(find_date("confirmed 3rd March 2025"), "2025-03-03")
        self.assertEqual(find_date("December 5, 2026"), "2026-12-05")
        self.assertEqual(find_date("2026-07-01 notes"), "2026-07-01")
        self.assertEqual(find_date("Updates, December 2026"), "2026-12")
        self.assertEqual(find_date("updates-2026-12.md"), "2026-12")

    def test_full_date_wins_over_month(self):
        self.assertEqual(find_date("December 2026: call on 4 Dec 2026"), "2026-12-04")

    def test_no_date(self):
        self.assertIsNone(find_date("Career Direction"))
        self.assertIsNone(find_date("Phase 2 has 3 steps"))
        self.assertIsNone(find_date("2026-13-40"))


class AsOfTests(unittest.TestCase):
    def test_deepest_heading_wins(self):
        path = ["Updates (December 2026)", "Career plan (19 Dec 2026)"]
        self.assertEqual(as_of_date(path, "notes.md"), "2026-12-19")

    def test_falls_back_to_file_name(self):
        self.assertEqual(as_of_date(["Career"], "updates-2026-12.md"), "2026-12")

    def test_unknown(self):
        self.assertIsNone(as_of_date(["Career"], "notes.md"))


if __name__ == "__main__":
    unittest.main()
