# OOTP schedules

Schedule files (`.lsdl`) for Out of the Park Baseball, and the scripts that build and check them. Most of this
is for the WBF: 40 teams, 162 games, two leagues of four divisions with five teams each.

## Each season

A [Discord bot](discord_reminder/) reminds the commissioners when it's time to load the new schedule.

1. Find the season's file, `wbf_actuals/wbf_schedule_<year>.lsdl`.
2. If it isn't there, build it (below).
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
python3 make_actuals.py --out wbf_preview     # build into another folder to try it out
python3 check_wbf.py --actuals                # check every season in wbf_actuals/
```

`make_actuals.py` continues from the latest season in the folder and never overwrites a file. It checks each
season before saving it.

## How it works

There are four templates, one for each interleague matchup of divisions. Seasons use them in turn, so every
division meets every division of the other league once in four years. For each season, `make_actuals.py`:

1. picks that year's template
2. shuffles the order of the series, so the calendar changes from year to year
3. chooses the days and home teams, within limits on home/road balance, days off and trip length
4. keeps the version with the fewest road trips

Every season ends with mostly division games. With five teams in a division, one always has to play outside it
on the final weekend, and that team rotates each year.

The full rules are in the comments at the top of each `.lsdl` file. The limits are set at the top of
`check_wbf.py`.

## What's here

| Path | What it is |
|---|---|
| `make_actuals.py` | Builds the season files |
| `check_wbf.py` | Checks templates or season files against the rules |
| `rebalance_wbf.py` | Builds templates from the legacy files, and picks days and home teams for `make_actuals.py` |
| `shuffle_rounds.py`, `wbf_files.py` | Helpers for the scripts above |
| `wbf_actuals/` | Season files to use in the league |
| `wbf_preview/` | Trial season files |
| `wbf_templates/` | The four current templates, with earlier versions in `legacy/` and `rebalanced_v1/` |
| `discord_reminder/` | The Discord reminder bot |
| Other `.lsdl` files | Schedules for other league sizes, not used by the WBF |
| `update_schedule.py` | Older one-off script that made `34team162_schedule.lsdl` from the 156-game version. Running it overwrites that file, and it needs Python 3.11 or older. |
