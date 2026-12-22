import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_nfl
import update_pwhl


def game(home, away, date="2026-12-01"):
    return {"date_time_played": f"{date}T19:00:00-08:00", "date_played": date,
            "home_team_name": home, "visiting_team_name": away, "venue_name": "Arena"}


class PwhlRenameTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        feeds = {10: [game("Vegas Vanguards", "Boston Fleet")], 11: [], 12: []}
        with patch.object(update_pwhl, "OUT_DIR", self.out), \
                patch.object(update_pwhl, "fetch_season", lambda sid: {"SiteKit": {"Schedule": feeds[sid]}}), \
                contextlib.redirect_stdout(io.StringIO()):
            update_pwhl.main()

    def test_original_filename_is_an_identical_copy(self):
        self.assertEqual({p.name for p in self.out.iterdir()},
                         {"all-teams.ics", "boston-fleet.ics", "vegas-vanguards.ics", "pwhl-las-vegas.ics"})
        self.assertEqual((self.out / "vegas-vanguards.ics").read_bytes(),
                         (self.out / "pwhl-las-vegas.ics").read_bytes())

    def test_new_name_is_shown_with_original_uid_and_venue_timezone(self):
        text = (self.out / "pwhl-las-vegas.ics").read_text(encoding="utf-8")
        self.assertIn("SUMMARY:Boston Fleet @ Vegas Vanguards", text)
        self.assertIn("UID:pwhl-2026-27-2026-12-01-boston-fleet-vs-pwhl-las-vegas@open-sports-cal", text)
        self.assertIn("X-TIMEZONE:America/Los_Angeles", text)

    def test_every_renamed_team_has_a_timezone(self):
        slugs = {update_pwhl.slug(name) for name in update_pwhl.TEAM_TZ}
        self.assertLessEqual(set(update_pwhl.ORIGINAL_SLUGS), slugs)


class NflGuardTests(unittest.TestCase):
    def test_empty_schedule_stops_before_calendars_are_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "all-teams.ics"
            existing.write_text("published", encoding="utf-8")
            with patch.object(update_nfl, "OUT_DIR", Path(tmp)), \
                    patch.object(update_nfl, "fetch_team_schedule", lambda abbr: []), \
                    contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                update_nfl.main()
            self.assertEqual(existing.read_text(encoding="utf-8"), "published")


if __name__ == "__main__":
    unittest.main()
