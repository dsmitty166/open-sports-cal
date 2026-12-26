# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project Overview

**open-sports-cal** is a public repository of iCalendar (`.ics`) files for sports events. Users subscribe to or download these files to get sports schedules in Google Calendar, Apple Calendar, and Microsoft Outlook. There is no build system, server, or application — this is a pure data repository.

---

## Folder Structure

```
<sport>/<league>/<season>/
  README.md
  all-teams.ics        ← every event in the league/season combined
  <team-slug>.ics      ← one file per team/participant (home + away games)
```

**Sport folder names in use:**
- `cricket/ipl/`
- `football/world-cup/`, `football/premier-league/`, `football/la-liga/`, `football/bundesliga/`, `football/serie-a/`, `football/ligue-1/`
- `basketball/nba/`, `basketball/ncaa-men/`, `basketball/ncaa-women/`
- `baseball/mlb/`
- `hockey/nhl/`
- `hockey/pwhl/`
- `tennis/grand-slams/`
- `motorsport/formula-1/`, `motorsport/motogp/`
- `american-football/nfl/`, `american-football/ncaa-fbs/`, `american-football/ncaa-fcs/`

**Season naming convention:**
- Single-year seasons: `2026` (NFL, F1, MotoGP), `2027` (MLB)
- Split-year seasons: `2026-27` (NBA, EPL, La Liga, Bundesliga, Serie A, Ligue 1, NHL, PWHL)
- Completed seasons stay in the repo as archives — subscriptions keep working, and the website flags them as "Completed" automatically (derived from last event date in `generate_manifest.py`)

---

## Validation

The static website also includes `docs/calendar.html`, `calendar.css`, `calendar.js`, `calendar-core.js`, and `calendar-storage.js` for a combined online calendar. It fetches selected hosted ICS files directly, without a backend. Named calendars use versioned device-only storage, with additive JSON backup import/export. Run `node --test tests/calendar*.test.cjs` for calendar parsing, timezone, duplicate, latest-season, and saved-calendar behavior. The existing calendar validation command below remains required.

Always run before committing:

```bash
python3 validate.py                                   # validate all files
python3 validate.py football/premier-league/2025-26   # validate one folder
```

CI runs the same script on every PR via `.github/workflows/validate.yml`. All calendar files must pass.

The daily auto-update validates each league right after its script runs. A league that fails is restored to its published files and reported at the end of the run; the other leagues are still committed.

### Teams renamed mid-season

A new team name in a feed creates a new filename, which fails the README sync check until it is handled:

1. Add the new and original slugs to `RENAMED_TEAMS` in `scripts/common.py`. The PWHL updater uses it to keep UIDs stable and to keep writing the original file, so existing subscriptions still refresh; other updaters need the same handling added. The manifest leaves these copies out of the team list.
2. Update team-name lookups in the updater (e.g. `TEAM_TZ`), or home games fall back to the wrong timezone.
3. Update the season README: new names in the team table, original filenames listed as renamed.
4. Add the old and new IDs to `RENAMED_IDS` in `docs/calendar-core.js` so saved calendars and shared links keep the team.

---

## Adding a New League or Season — Step-by-Step

1. **Create the folder**
   ```bash
   mkdir -p <sport>/<league>/<season>
   ```

2. **Write a generation script** (see template below), run it, then **delete it** — scripts are never committed. Use the naming pattern `_gen_<league>.py` (gitignored).

3. **Validate**
   ```bash
   python3 validate.py <sport>/<league>/<season>
   ```

4. **Add a `README.md`** in the new season folder (see README Conventions section).

5. **Update the root `README.md`** — add a row to the Available Calendars table and the Data Sources table.

6. **Update `CLAUDE.md`** — add the new league to the folder structure list and data sources table.

---

## Generation Script Template

Scripts are written in Python, run once, then deleted. No third-party libraries — only the standard library. The pattern used across all existing leagues:

```python
#!/usr/bin/env python3
import json, urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT_DIR = Path("<sport>/<league>/<season>")
DTSTAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

def slug(name):
    return (name.lower()
            .replace(" ", "-").replace(".", "").replace("'", "")
            .replace("/", "-").replace("&", "and")
            .replace("ü","u").replace("ö","o").replace("ä","a")
            .replace("í","i").replace("é","e").replace("á","a"))

def fmt_utc(dt):
    return dt.strftime("%Y%m%dT%H%M%SZ")

def make_vevent(uid, summary, dtstart, dtend, location, description, categories, timezone=""):
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTART:{dtstart}",
        f"DTEND:{dtend}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        f"LOCATION:{location}",
        f"CATEGORIES:{categories}",
        "STATUS:CONFIRMED",
        f"DTSTAMP:{DTSTAMP}",
    ]
    if timezone:
        lines.append(f"X-TIMEZONE:{timezone}")
    lines.append("END:VEVENT")
    return "\r\n".join(lines)

def make_calendar(events, cal_name, prodid_label):
    header = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//open-sports-cal//{prodid_label}//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{cal_name}",
        "X-WR-TIMEZONE:UTC",
        "X-WR-CALDESC:https://dsmitty166.github.io/open-sports-cal/",
    ])
    return f"{header}\r\n" + "\r\n".join(events) + "\r\nEND:VCALENDAR\r\n"

# --- fetch data, build events, write files ---
# all-teams
all_events = [...]
(OUT_DIR / "all-teams.ics").write_text(
    make_calendar(all_events, "<League> - All Teams", "<League Season>"), encoding="utf-8")

# per-team
for team in teams:
    team_events = [e for e in all_events if team in e]
    (OUT_DIR / f"{slug(team)}.ics").write_text(
        make_calendar(team_events, f"<League> - {team}", "<League Season>"), encoding="utf-8")
```

---

## iCalendar File Format

### Calendar wrapper

Every `.ics` file must start and end exactly like this:

```
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//open-sports-cal//<League Season>//EN
CALSCALE:GREGORIAN
METHOD:PUBLISH
X-WR-CALNAME:<Calendar display name>
X-WR-TIMEZONE:UTC
X-WR-CALDESC:https://dsmitty166.github.io/open-sports-cal/
<VTIMEZONE block — only for IST leagues>
<VEVENT blocks>
END:VCALENDAR
```

### VTIMEZONE block (IST only — IPL)

Include this block immediately after the calendar header, before the first VEVENT:

```
BEGIN:VTIMEZONE
TZID:Asia/Kolkata
BEGIN:STANDARD
TZOFFSETFROM:+0530
TZOFFSETTO:+0530
TZNAME:IST
DTSTART:19700101T000000
END:STANDARD
END:VTIMEZONE
```

### VEVENT — team sport (UTC)

```
BEGIN:VEVENT
UID:mlb-2026-2026-03-25-new-york-yankees-vs-san-francisco-giants@open-sports-cal
DTSTART:20260325T201000Z
DTEND:20260325T231000Z
SUMMARY:New York Yankees @ San Francisco Giants
DESCRIPTION:MLB 2026\nNew York Yankees @ San Francisco Giants\nOracle Park
LOCATION:Oracle Park
CATEGORIES:Baseball,MLB,MLB 2026
STATUS:CONFIRMED
DTSTAMP:20260329T230000Z
X-TIMEZONE:America/Los_Angeles
END:VEVENT
```

### VEVENT — cricket / IST timezone

```
BEGIN:VEVENT
UID:ipl2026-match01@open-sports-cal
DTSTART;TZID=Asia/Kolkata:20260328T193000
DTEND;TZID=Asia/Kolkata:20260328T233000
SUMMARY:Royal Challengers Bengaluru vs Sunrisers Hyderabad
DESCRIPTION:IPL 2026 — Match 1\nRoyal Challengers Bengaluru vs Sunrisers Hyderabad\n7:30 PM IST\nM. Chinnaswamy Stadium, Bengaluru
LOCATION:M. Chinnaswamy Stadium, Bengaluru
CATEGORIES:Cricket,IPL,IPL 2026
STATUS:CONFIRMED
DTSTAMP:20260329T230449Z
END:VEVENT
```

### VEVENT — motorsport

```
BEGIN:VEVENT
UID:f1-2026-r01-race@open-sports-cal
DTSTART:20260308T040000Z
DTEND:20260308T060000Z
SUMMARY:Australian Grand Prix
DESCRIPTION:F1 2026 — Round 1 of 22\nAustralian Grand Prix\nAlbert Park Grand Prix Circuit\nMelbourne, Australia
LOCATION:Albert Park Grand Prix Circuit, Melbourne, Australia
CATEGORIES:Motorsport,Formula 1,F1 2026
STATUS:CONFIRMED
DTSTAMP:20260329T231717Z
X-TIMEZONE:Australia/Melbourne
END:VEVENT
```

### VEVENT — tennis (all-day, multi-day)

```
BEGIN:VEVENT
UID:tennis-2026-wimbledon@open-sports-cal
DTSTART;VALUE=DATE:20260629
DTEND;VALUE=DATE:20260713
SUMMARY:Wimbledon 2026
DESCRIPTION:Tennis Grand Slam 2026\nWimbledon 2026\nAll England Club, London, UK\nSurface: Grass
LOCATION:All England Club, London, UK
STATUS:CONFIRMED
DTSTAMP:20260329T231717Z
END:VEVENT
```

Note: `DTEND` for all-day events is the day **after** the last day (exclusive), matching RFC 5545.

---

## Field-by-Field Rules

### UID
Format: `<identifier>@open-sports-cal`

Identifier patterns by sport:
- IPL: `ipl<year>-match<NN>` → `ipl2026-match01@open-sports-cal`
- MLB/NBA/NHL/NFL: `<league>-<season>-<date>-<away-slug>-vs-<home-slug>` → `nhl-2025-26-2025-10-08-bruins-vs-capitals@open-sports-cal`
- F1: `f1-<year>-r<NN>-race` or `f1-<year>-r<NN>-sprint` → `f1-2026-r01-race@open-sports-cal`
- MotoGP: `motogp-<year>-r<NN>` → `motogp-2026-r01@open-sports-cal`
- Soccer: `<league-code>-<index>` → `epl-2025-0@open-sports-cal`
- Tennis: `tennis-<year>-<slam-slug>` → `tennis-2026-wimbledon@open-sports-cal`

UIDs must be unique within each `.ics` file.

### SUMMARY
| Sport | Format | Example |
|-------|--------|---------|
| Cricket | `Home vs Away` | `Mumbai Indians vs Kolkata Knight Riders` |
| Football/Soccer | `Away @ Home` | `Arsenal @ Liverpool` |
| Basketball | `Away @ Home` | `Boston Celtics @ New York Knicks` |
| Baseball | `Away @ Home` | `New York Yankees @ San Francisco Giants` |
| Hockey | `Away @ Home` | `Toronto Maple Leafs @ Boston Bruins` |
| American Football (NFL) | `Away @ Home` | `Chicago Bears @ Green Bay Packers` |
| F1 race | `<Grand Prix Name>` | `Australian Grand Prix` |
| F1 sprint | `<Grand Prix Name> — Sprint` | `Chinese Grand Prix — Sprint` |
| F1 race (sprint weekend) | `<Grand Prix Name> (Sprint Weekend)` | `Chinese Grand Prix (Sprint Weekend)` |
| MotoGP | `<Grand Prix Name>` | `Thai Grand Prix` |
| Tennis | `<Tournament Name> <Year>` | `Wimbledon 2026` |

### DESCRIPTION
Use `\n` (literal backslash-n) to separate lines within the DESCRIPTION value. Include:
- League and season
- Match/event details (teams or name)
- Time in local timezone (for IST events)
- Venue

### LOCATION
Full venue name and city. Examples:
- `Wankhede Stadium, Mumbai`
- `M. Chinnaswamy Stadium, Bengaluru`
- `Albert Park Grand Prix Circuit, Melbourne, Australia`

### CATEGORIES
Comma-separated, no spaces after commas:
- Cricket: `Cricket,IPL,IPL 2026`
- Football: `Football,Premier League,Premier League 2025-26`
- Basketball: `Basketball,NBA,NBA 2025-26`
- Baseball: `Baseball,MLB,MLB 2026`
- Hockey: `Hockey,NHL,NHL 2025-26`
- American Football: `American Football,NFL,NFL 2026`
- F1: `Motorsport,Formula 1,F1 2026`
- MotoGP: `Motorsport,MotoGP,MotoGP 2026`
- Tennis: `Tennis,Grand Slam,<Tournament Name>`

### DTSTART / DTEND
- **UTC (all sports except IPL):** `DTSTART:20260308T040000Z`
- **IST (IPL only):** `DTSTART;TZID=Asia/Kolkata:20260328T193000`
- **All-day (Tennis, NFL flex games):** `DTSTART;VALUE=DATE:20260629`
- Line endings within the file must be `\r\n` (CRLF) per RFC 5545

### X-TIMEZONE
A custom property that records the **venue's IANA timezone**. Used by the website to display the event's local time alongside the user's local time.

- Required for all UTC-based events (team sports, motorsport, soccer)
- **Not** needed for IPL (timezone already in `DTSTART;TZID=Asia/Kolkata`)
- **Not** needed for Tennis (all-day events have no clock time)
- Value must be a valid IANA timezone string, e.g. `America/New_York`, `Europe/London`, `Australia/Melbourne`
- Set it per-event in `make_vevent` using the `timezone` parameter; for fixed-location leagues (soccer, F1, MotoGP) derive it from a lookup dict; for multi-city leagues (NBA, MLB) look up the home team's city

Examples:
```
X-TIMEZONE:America/Los_Angeles    # Oracle Park, San Francisco
X-TIMEZONE:Europe/London          # Premier League home games in England
X-TIMEZONE:Australia/Melbourne    # Albert Park, F1
```

### Event Durations
| Sport | Duration | Rationale |
|-------|----------|-----------|
| Cricket T20 (IPL) | 4 hours | Match + breaks |
| Football / Soccer | 2 hours | 90 min + buffer |
| Basketball (NBA) | 3 hours | Game + overtime buffer |
| Baseball (MLB) | 3 hours | Average game length |
| Hockey (NHL) | 3 hours | Game + overtime buffer |
| American Football (NFL) | 3 hours | Game + overtime buffer |
| F1 race | 2 hours | Typical race duration |
| F1 sprint | 1 hour | Sprint race length |
| MotoGP race | 90 minutes | Typical race duration |
| Tennis Grand Slams | Full tournament window | All-day multi-day event |

### DTSTAMP
Always the UTC timestamp of when the file was generated:
```python
DTSTAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
```

---

## Team File Naming (Slug Rules)

Python slug function used across all generation scripts:

```python
def slug(name):
    return (name.lower()
            .replace(" ", "-").replace(".", "").replace("'", "")
            .replace("/", "-").replace("&", "and")
            .replace("ü","u").replace("ö","o").replace("ä","a")
            .replace("í","i").replace("é","e").replace("á","a"))
```

Examples:
- `Mumbai Indians` → `mumbai-indians.ics`
- `FC Bayern München` → `fc-bayern-munchen.ics`
- `Borussia Mönchengladbach` → `borussia-monchengladbach.ics`
- `Atlético de Madrid` → `atletico-de-madrid.ics`
- `1. FC Köln` → `1-fc-koln.ics`

`all-teams.ics`, `all-races.ics`, `all-grand-slams.ics` are exempt from the slug rule.

---

## Data Sources

| League | Source | Fetch method |
|--------|--------|-------------|
| IPL | BCCI official PDF (`documents.iplt20.com`) | Download PDF → `pdftotext` → hardcode parsed data |
| FIFA World Cup | `fifa.com` / `nbcsports.com` | Hardcoded (official schedule published) |
| MLB | `statsapi.mlb.com` | Live API, fetch month-by-month |
| NBA | `fixturedownload.com/feed/json/nba-2026` | Live JSON feed; skip games with TBD teams (e.g. in-season tournament placeholders); playoffs from ESPN scoreboard (season type 3) once released |
| NHL | `api-web.nhle.com/v1/schedule/{date}` | Live API, fetch week-by-week |
| PWHL | `lscluster.hockeytech.com/feed/?feed=modulekit&view=schedule&key=446521baf8c38984&client_code=pwhl` | Live API; 2026-27 regular season is released in blocks: season_id=10 (November) + 11 (December–April), playoffs in 12 |
| Premier League | `fixturedownload.com/feed/json/epl-2025` | Live JSON feed |
| La Liga | `fixturedownload.com/feed/json/la-liga-2025` | Live JSON feed |
| Bundesliga | `fixturedownload.com/feed/json/bundesliga-2025` | Live JSON feed |
| Serie A | `fixturedownload.com/feed/json/serie-a-2025` | Live JSON feed |
| Ligue 1 | `fixturedownload.com/feed/json/ligue-1-2025` | Live JSON feed |
| Formula 1 | `formula1.com` / `f1calendar.com` | Hardcoded (no public API) |
| MotoGP | `motogp.com/en/calendar/2026` | Hardcoded (no public API) |
| Tennis | ATP / WTA official announcements; ESPN tennis scoreboard for dates | Hardcoded + ESPN; 2027 slam dates not announced yet — add the season once they are |
| NFL | `site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{abbr}/schedule` | Live API, fetch per-team and dedupe by event id |

### ESPN NFL schedule API

Fetch one schedule per team (32 requests), dedupe by event id (every game appears twice). `season=2026` returns the regular season; `seasonType.type == 2` marks regular-season events.

```python
url = ("https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/"
       f"{abbr}/schedule?season=2026&seasontype=2")
# Each event: date ("2026-09-10T00:20Z"), week.number, competitions[0]
# .competitors[] (homeAway + team.displayName), venue.fullName, notes
```

Always pass `seasontype=2` to ESPN team schedules (NFL, NCAA, NBA broadcasts). Without it ESPN returns only the current phase, so once the postseason starts regular-season games disappear and teams without a postseason game come back empty.

Team abbreviations: `wsh` for Washington, `jax` for Jacksonville, `lv` for Las Vegas.

Kickoff times for flex games (weeks 16–18) are announced late in the season. Until then ESPN returns a placeholder time ending in `T05:00Z` (midnight ET) with a "Flex Game" note — emit these as all-day events (`DTSTART;VALUE=DATE`) with a "Kickoff time TBD" description line; the daily auto-update converts them to timed events once real times appear. `api.nfl.com` requires OAuth, so ESPN is the source of record.

### fixturedownload.com JSON feed

```python
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"  # User-Agent required

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

games = fetch_json("https://fixturedownload.com/feed/json/epl-2026")
# Each game: {"DateUtc": "2025-08-15 19:00:00Z", "HomeTeam": "Liverpool",
#              "AwayTeam": "Bournemouth", "Location": "Anfield", ...}
```

League codes for the 2026-27 season: `epl-2026`, `la-liga-2026`, `bundesliga-2026`, `serie-a-2026`, `ligue-1-2026`, `nba-2026`

When adding a new season (e.g. 2027-28), increment the year suffix: `epl-2027`, etc.

### MLB Stats API

Fetch month-by-month to avoid response size limits. Season runs late March–late September.

```python
import urllib.request, json

def fetch_mlb_month(season, start, end):
    fields = "dates,date,games,gamePk,gameDate,teams,away,home,team,name,venue"
    url = (f"https://statsapi.mlb.com/api/v1/schedule"
           f"?sportId=1&season={season}&gameType=R"
           f"&startDate={start}&endDate={end}&fields={fields}")
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.loads(r.read())
    games = []
    for date_obj in data.get("dates", []):
        for game in date_obj.get("games", []):
            games.append({
                "date":  date_obj["date"],
                "dt":    game["gameDate"],   # ISO UTC e.g. "2026-03-25T20:10:00Z"
                "away":  game["teams"]["away"]["team"]["name"],
                "home":  game["teams"]["home"]["team"]["name"],
                "venue": game.get("venue", {}).get("name", "TBD"),
            })
    return games
```

### MLB Stats API — start-time TBD

For seasons announced before game times are published (e.g. MLB 2027), the API
returns `status.startTimeTBD: true` with a placeholder `gameDate` ending in
`:33`. Emit such games as all-day events (`DTSTART;VALUE=DATE`) with a
"Start time TBD" note — the daily auto-update converts them to timed events
once the API publishes real times.

### IPL schedule extraction

```bash
# Download official BCCI PDF
curl -L "<pdf-url>" -o /tmp/ipl_schedule.pdf
pdftotext /tmp/ipl_schedule.pdf -   # outputs parseable text table
```

The PDF text output is clean enough to read directly. Hardcode the parsed match data in the generation script.

---

## README Conventions

Every `<sport>/<league>/<season>/README.md` must include:

1. **Header** — league full name, team/match count, season date range
2. **Timezone note** — UTC or IST, and that the calendar app auto-converts
3. **All-teams subscribe block** — raw GitHub URL template + download link
4. **Team table** — full team names with individual `.ics` download links
5. **Subscribe instructions** — Google Calendar, Apple Calendar (macOS + iOS), Microsoft Outlook
6. **Key dates** (if applicable) — season start/end, playoffs, finals
7. **Data source** — link to the official source

Raw URL pattern (use `<username>` as placeholder until the repo is pushed to GitHub):
```
https://raw.githubusercontent.com/<username>/open-sports-cal/main/<sport>/<league>/<season>/<file>.ics
```

The root `README.md` maintains:
- **Available Calendars** table — one row per league
- **Data Sources** table — one row per league with source link

---

## What to Update When Adding a League

| File | What to change |
|------|----------------|
| `<sport>/<league>/<season>/README.md` | Create new file |
| `README.md` | Add row to Available Calendars + Data Sources tables |
| `CLAUDE.md` | Add to folder structure list + data sources table |
| `validate.py` | No change needed — automatically picks up new `.ics` files |


### NCAA Division I calendars

| League | Source | Fetch method |
|--------|--------|--------------|
| NCAA Men's Basketball | ESPN public JSON API | Per-team schedules, season=2027 for 2026-27; Division I group 50 |
| NCAA Women's Basketball | ESPN public JSON API | Per-team schedules, season=2027 for 2026-27; Division I group 50 |
| NCAA FBS Football | ESPN public JSON API | Per-team schedules, season=2026; division group 80; bowls and College Football Playoff from the scoreboard (season type 3) |
| NCAA FCS Football | ESPN public JSON API | Per-team schedules, season=2026; division group 81 |

`python scripts/update_ncaa.py` updates all four calendars daily via the existing auto-update workflow. ESPN is a broadcaster source, used as for NFL; it is not an official NCAA API.

Roster: `https://sports.core.api.espn.com/v2/sports/{sport}/leagues/{league}/seasons/{year}/types/2/groups/{group}/teams?limit=1000`.
Schedule: `https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams/{id}/schedule?season={year}&seasontype=2`.
Basketball league codes: `mens-college-basketball`, `womens-college-basketball`; football: `college-football`. Sport is `basketball` or `football` (output folder `american-football` for football).

Follow the group hierarchy through every level: Sun Belt and SWAC teams have an extra conference-division level. Exclude historical entries outside the requested division and unresolved bracket teams. Include only season type 2 (regular season), plus bowl and College Football Playoff games in FBS. Division aggregates include interdivision games; only member teams receive individual files. Iowa (ESPN team ID 2294) must be present in FBS and both basketball outputs.

FBS postseason: `https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?seasontype=3&dates={year}&groups=80&limit=500` returns every bowl and College Football Playoff game in one request. The FCS postseason (group 81, including the Celebration Bowl) is not included. Select games by `season.type == 3`, not by name: not every bowl has "Bowl" in its name. Check `season.year` as well, because `dates` also matches January games of the previous season. Undecided teams have negative IDs (`-1`, `-2`); skip those games until both teams are known, and the daily update then adds them. The note headline names the game; put it in DESCRIPTION. Append the bowl name or playoff round to SUMMARY, e.g. `Oklahoma State Cowboys @ Clemson Tigers (Pop-Tarts Bowl)` or `Iowa Hawkeyes @ Notre Dame Fighting Irish (CFP Quarterfinal)`. CATEGORIES end in `Bowl Games 2026` or `CFP 2026`. If either group was already published and the feed returns none of it, the update aborts instead of removing those games.

NCAA UID format: `<league-key>-<ESPN-event-id>@open-sports-cal` (for example `ncaa-fbs-401858426@open-sports-cal`). Never include the date in these UIDs: it can change. Team filenames normalize punctuation/diacritics to lowercase ASCII letters, numbers, and hyphens; collisions abort generation.

Use UTC for announced times and resolve `X-TIMEZONE` from the actual venue address, including neutral sites. Unknown timezones abort the update rather than defaulting to a potentially wrong zone. Games with ESPN `timeValid: false` have confirmed dates but unannounced times: emit all-day events with a `Start time TBD` note, using the UTC date of ESPN's midnight-Eastern placeholder. This extends the existing NFL/MLB TBD-time exception to NCAA games. Event duration is three hours for basketball and football. Fold content lines at 75 UTF-8 octets and write CRLF bytes.

Fetch and check all four feeds before replacing calendars; a network error, empty active-team schedule, or wrong season aborts the run. When adding future seasons, change `CONFIGS` in the updater, keep completed folders untouched, create the new season READMEs, and update the root tables.


### Broadcast metadata

`scripts/broadcasts.py` extracts published US TV and streaming listings from ESPN, excluding radio and non-US feeds. NCAA and NFL use their existing schedule responses; NBA retains fixturedownload.com for schedules and enriches with ESPN per-team feeds. Announced networks are stored in escaped `X-BROADCAST` TEXT and in a `Broadcast:` description line; missing listings use `Broadcast not announced`. Broadcast metadata must never change existing event UIDs, dates, opponents, or venues. `make_vevent(..., broadcast=...)` folds metadata-bearing events at 75 UTF-8 octets, except legacy UID lines which stay unbroken for compatibility with the repository validator. The manifest and browser parser expose the field for both schedule views. Run `python -m unittest discover -s tests` as well as the calendar JS tests and `validate.py`. Broadcasts are broadcaster names, not stream URLs or local channel numbers, and availability is regional.
