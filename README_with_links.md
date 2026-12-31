# OOTP schedules

GitHub repo: <https://github.com/jvanderz22/ootp-schedules>

Schedule files (`.lsdl`) for Out of the Park Baseball, and the scripts that build and check them. Most of this
is for the WBF: 40 teams, 162 games, two leagues of four divisions with five teams each.

## Each season

A [Discord bot](https://github.com/jvanderz22/ootp-schedules/tree/main/discord_reminder) reminds the commissioners when it's time to load the new schedule.

1. Find the season's file, `wbf_schedule_<year>.lsdl`, in [`wbf_actuals/`](https://github.com/jvanderz22/ootp-schedules/tree/main/wbf_actuals).
2. If it isn't there, build it (below). Seasons 2123-2142 are already built.
3. Load it in OOTP.

Once a season is in use, its file is the official copy. Building the same season again can give a different
schedule.

## Building schedules

You need Python 3 and OR-Tools:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install ortools
```

Then:

```sh
python3 make_actuals.py --next                # show which season would be built next
python3 make_actuals.py                       # build the next 4 seasons into wbf_actuals/
python3 make_actuals.py --out wbf_trial       # build into a new folder to try it out, starting from 2123
python3 check_wbf.py --actuals                # check every season in wbf_actuals/
```

`make_actuals.py` continues from the latest season in the folder and never overwrites a file. It checks each
season before saving it. Keep the earlier seasons in the folder: it reads them to share out home openers.

## How it works

There are four templates, one for each interleague matchup of divisions. Seasons use them in turn, so every
division meets every division of the other league once in four years. For each season, `make_actuals.py`:

1. picks that year's template
2. shuffles the order of the series, so the calendar changes from year to year
3. chooses the days and home teams, within limits on home/road balance, days off and trip length
4. repeats this for several orders and keeps the one with the best travel: fewer trips, fewer one-series
   homestands and trips, and less switching between home and road

## Schedule rules

### What differs between templates

The templates share every rule except the interleague matchups:

| Template | League 1 v league 2 divisions | Seasons |
|---|---|---|
| [1](https://github.com/jvanderz22/ootp-schedules/blob/main/wbf_templates/WBF_SCHEDULE_1.lsdl) | D1 v D1, D2 v D2, D3 v D3, D4 v D4 | 2124, 2128, 2132, ... |
| [2](https://github.com/jvanderz22/ootp-schedules/blob/main/wbf_templates/WBF_SCHEDULE_2.lsdl) | D1 v D2, D2 v D3, D3 v D4, D4 v D1 | 2125, 2129, 2133, ... |
| [3](https://github.com/jvanderz22/ootp-schedules/blob/main/wbf_templates/WBF_SCHEDULE_3.lsdl) | D1 v D3, D2 v D4, D3 v D1, D4 v D2 | 2126, 2130, 2134, ... |
| [4](https://github.com/jvanderz22/ootp-schedules/blob/main/wbf_templates/WBF_SCHEDULE_4.lsdl) | D1 v D4, D2 v D1, D3 v D2, D4 v D3 | 2123, 2127, 2131, ... |

The team that plays outside its division on the final weekend changes by season, not by template. With five teams
in a division, one always has to. It is the same position in all eight divisions, moving down one each year: the
fourth team in 2123, the fifth in 2124, the first in 2125, and so on. Every team has four turns in 20 years.

Teams 1-20 are league 1 and 21-40 are league 2, five per division in order.

### Matchups

| Opponents | Games against each | Total |
|---|---|---|
| 4 division rivals | 14 (7 home, 7 road) | 56 |
| 15 other teams in the league | 6 (3 home, 3 road) | 90 |
| 4 teams in the interleague division | 3 (all at one park; each team hosts two of the four) | 12 |
| The fifth team in that division | 4 (2 home, 2 road) | 4 |

Every team plays 81 home and 81 road games.

### Rules for every season

**Home and road balance**

- Home games are 3-7 of the first 10, 7-13 of the first 20, 12-18 of the first 30 and 17-23 of the first 40.
- Home games minus road games stays within 7 either way for the first 40 games, and within 10 after that.
- No homestand or road trip is longer than 13 games.
- Home openers rotate. No team gets more than two more than any other over the seasons in the folder.

**Calendar**

- No team plays more than 20 days in a row.
- At least two of the first four rounds of series are division rounds, when four of every five teams play a rival.
- Two teams have at least three other series between their meetings.
- Interleague play is in late April, late May and mid-June.

**Season finish**

- Everyone ends with three games Monday-Wednesday, Thursday off, then three games Friday-Sunday.
- In its last five series, every team plays each division rival once and one other team from its league.
- Every team hosts one to three of those four division series.

**Goals, met as far as the rules allow**

- Homestands and road trips last at least two series.
- No team switches between home and road for more than four series in a row.
- Every team hosts exactly two of its last four division series.

The templates themselves were built before some of these rules, so the season files are the ones to use. Each
`.lsdl` file also lists its rules in the comments at the top. The limits are set in [`check_wbf.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/check_wbf.py), except the
13-game trip limit, which is in [`wbf_files.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/wbf_files.py).

## What's here

| Path | What it is |
|---|---|
| [`make_actuals.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/make_actuals.py) | Builds the season files |
| [`check_wbf.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/check_wbf.py) | Checks templates or season files against the rules |
| [`rebalance_wbf.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/rebalance_wbf.py) | Builds templates from the legacy files, and picks days and home teams for `make_actuals.py` |
| [`shuffle_rounds.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/shuffle_rounds.py), [`wbf_files.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/wbf_files.py) | Helpers for the scripts above |
| [`wbf_actuals/`](https://github.com/jvanderz22/ootp-schedules/tree/main/wbf_actuals) | Season files to use in the league |
| [`wbf_preview/`](https://github.com/jvanderz22/ootp-schedules/tree/main/wbf_preview) | Older trial seasons, built before some of the current rules |
| [`wbf_templates/`](https://github.com/jvanderz22/ootp-schedules/tree/main/wbf_templates) | The four current templates, with earlier versions in `legacy/` and `rebalanced_v1/` |
| [`discord_reminder/`](https://github.com/jvanderz22/ootp-schedules/tree/main/discord_reminder) | The Discord reminder bot |
| Other `.lsdl` files | Schedules for other league sizes, not used by the WBF |
| [`update_schedule.py`](https://github.com/jvanderz22/ootp-schedules/blob/main/update_schedule.py) | Older one-off script that made `34team162_schedule.lsdl` from the 156-game version. Running it overwrites that file, and it needs Python 3.11 or older. |
