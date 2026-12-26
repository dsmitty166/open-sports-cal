import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_ncaa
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


IOWA, IRISH = ("2294", "Iowa Hawkeyes"), ("87", "Notre Dame Fighting Irish")
COTTON_BOWL = "College Football Playoff Quarterfinal at the Goodyear Cotton Bowl Classic"


def ncaa_event(event_id, date, away, home, headline=None, year=2026, postseason=True):
    # Team schedules and the postseason scoreboard keep the season type in different places.
    season = ({"season": {"year": year, "type": 3}} if postseason
              else {"season": {"year": year}, "seasonType": {"type": 2}})
    return {"id": event_id, "date": date, **season,
            "competitions": [{
                "date": date, "timeValid": True, "neutralSite": postseason,
                "competitors": [{"homeAway": side, "team": {"id": tid, "displayName": name}}
                                for side, (tid, name) in (("away", away), ("home", home))],
                "venue": {"fullName": "AT&T Stadium", "address": {"city": "Arlington", "state": "TX"}},
                "notes": [{"headline": headline}] if headline else [],
                "broadcasts": [{"names": ["TNT"]}]}]}


class NcaaPostseasonTests(unittest.TestCase):
    config = next(c for c in update_ncaa.CONFIGS if c[4] == "ncaa-fbs")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())  # Runs first: Windows cannot delete the current folder.
        os.chdir(tmp.name)
        self.out = Path("american-football/ncaa-fbs/2026")
        self.regular = ncaa_event("1", "2026-09-05T20:15Z", IRISH, IOWA, "Shamrock Series", postseason=False)
        self.quarterfinal = ncaa_event("2", "2027-01-01T17:00Z", IOWA, IRISH, COTTON_BOWL)
        self.bowl = ncaa_event("8", "2026-12-16T02:00Z", IRISH, IOWA, "Frisco Football Classic")

    def update(self, scoreboard):
        def fetch(url):
            if "/scoreboard?" in url:
                return {"events": scoreboard}
            if "/groups/80/teams?" in url:
                items = [{"$ref": f"http://espn/teams/{tid}?lang=en"} for tid, _ in (IOWA, IRISH)]
                return {"pageCount": 1, "count": 2, "items": items}
            tid, name = next(t for t in (IOWA, IRISH) if f"/teams/{t[0]}/schedule" in url)
            return {"team": {"id": tid, "displayName": name, "groups": {"id": "80"}}, "events": [self.regular]}
        with patch.object(update_ncaa, "fetch_json", fetch), contextlib.redirect_stdout(io.StringIO()):
            update_ncaa.write_league(update_ncaa.load_league(self.config))

    def test_playoff_game_is_added_to_the_aggregate_and_both_teams(self):
        self.update([self.quarterfinal])
        for name in ("all-teams", "iowa-hawkeyes", "notre-dame-fighting-irish"):
            text = (self.out / f"{name}.ics").read_bytes().decode("utf-8").replace("\r\n ", "")
            self.assertEqual(text.count("BEGIN:VEVENT"), 2, name)
            self.assertIn("UID:ncaa-fbs-2@open-sports-cal", text)
            self.assertIn("SUMMARY:Iowa Hawkeyes @ Notre Dame Fighting Irish (CFP Quarterfinal)\r\n", text)
            self.assertIn(COTTON_BOWL, text)
            self.assertIn("CATEGORIES:American Football,NCAA FBS Football,CFP 2026\r\n", text)
            self.assertIn("DTSTART:20270101T170000Z", text)
            # The regular-season game keeps its original title and category.
            self.assertIn("SUMMARY:Notre Dame Fighting Irish @ Iowa Hawkeyes\r\n", text)
            self.assertIn("CATEGORIES:American Football,NCAA FBS Football,NCAA FBS Football 2026\r\n", text)

    def test_bowl_game_is_titled_with_its_name(self):
        self.update([self.bowl])
        for name in ("all-teams", "iowa-hawkeyes", "notre-dame-fighting-irish"):
            text = (self.out / f"{name}.ics").read_bytes().decode("utf-8").replace("\r\n ", "")
            self.assertEqual(text.count("BEGIN:VEVENT"), 2, name)
            self.assertIn("UID:ncaa-fbs-8@open-sports-cal", text)
            self.assertIn("SUMMARY:Notre Dame Fighting Irish @ Iowa Hawkeyes (Frisco Football Classic)\r\n", text)
            self.assertIn("CATEGORIES:American Football,NCAA FBS Football,Bowl Games 2026\r\n", text)

    def test_undecided_slots_and_previous_seasons_are_left_out(self):
        tbd = ("-1", "TBD"), ("-2", "TBD")
        self.update([
            self.quarterfinal,
            ncaa_event("3", "2027-01-15T00:30Z", *tbd, "College Football Playoff Semifinal at the Orange Bowl"),
            ncaa_event("4", "2027-01-15T00:30Z", IOWA, tbd[1], "College Football Playoff Semifinal at the Sugar Bowl"),
            ncaa_event("5", "2026-12-31T17:00Z", *tbd, "ReliaQuest Bowl"),
            ncaa_event("6", "2026-01-01T21:00Z", IOWA, IRISH, COTTON_BOWL, year=2025),
        ])
        text = (self.out / "all-teams.ics").read_text(encoding="utf-8")
        self.assertEqual([f"ncaa-fbs-{i}@" in text for i in range(1, 7)], [True, True, False, False, False, False])

    def test_published_postseason_games_are_not_dropped_when_the_source_loses_them(self):
        self.update([])  # Before matchups are announced.
        self.update([self.bowl, self.quarterfinal])
        published = (self.out / "all-teams.ics").read_bytes()
        for remaining, lost in (([self.bowl], "CFP 2026"), ([self.quarterfinal], "Bowl Games 2026")):
            with self.assertRaisesRegex(ValueError, f"Published {lost} missing"):
                self.update(remaining)
        self.assertEqual((self.out / "all-teams.ics").read_bytes(), published)

    def test_every_round_is_labelled(self):
        for headline, expected in {
            "College Football Playoff First Round Game": "(CFP First Round)",
            "College Football Playoff Semifinal at the Capital One Orange Bowl": "(CFP Semifinal)",
            "College Football Playoff National Championship Presented by AT&T": "(CFP National Championship)",
            "College Football Playoff Game": "(CFP)",
        }.items():
            game = ncaa_event("7", "2027-01-01T17:00Z", IOWA, IRISH, headline)
            vevent = update_ncaa.build_event(game, "ncaa-fbs", "NCAA FBS Football", "2026")[0]
            self.assertIn(expected, vevent.replace("\r\n ", ""))


if __name__ == "__main__":
    unittest.main()
