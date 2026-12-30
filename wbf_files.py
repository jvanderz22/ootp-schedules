"""Shared by rebalance_wbf.py and make_actuals.py: renumber teams and write schedule files."""
import re

from check_wbf import (EARLY_DIVISION_ROUNDS, EARLY_GAMES, FILES, FINISH_HOME_SERIES, MAX_DAYS_WITHOUT_OFF,
                       MAX_LEAD, MAX_LEAD_EARLY, MIN_ROUNDS_BETWEEN, OPENING_HOME_GAMES, TARGET_ALTERNATING,
                       TEAMS, division, expected_opponent, final_weekend_outsiders, league)

LONGEST_STAND = 13  # games; the legacy files allow 14


def renumbering(outsiders, turn):
    """{team: new number} that moves the final-weekend outsiders to this turn's place in their division."""
    shift = {(league(t), division(t)): turn - (t - 1) for t in outsiders}
    result = {}
    for team in TEAMS:
        first = (team - 1) // 5 * 5
        result[team] = first + (team - 1 - first + shift[league(team), division(team)]) % 5 + 1
    return result


def rotate(games, turn):
    """Renumber teams inside each division so the right one is outside on the final weekend."""
    new = renumbering(final_weekend_outsiders(games), turn)
    return [(day, new[away], new[home]) for day, away, home in games]


BUILT_TEMPLATE = """\
# Based on the 40 team schedule posted 2008/04/14.
#  1. The season is 51 rounds of series with all 40 teams in each. Whole
#     rounds traded places so the last 5 are a round robin in every division.
#  2. Series days were adjusted to fit, with as few changes as possible.
#     Some division series traded lengths, 3 games for 4.
#  3. Home teams were chosen again by a solver to meet the limits above
#     with as few home/road switches and one-series stands as it could find.
#  4. Teams were renumbered inside their divisions to make the four files
#     and to rotate the final weekend.
#
# Built by rebalance_wbf.py and tested by check_wbf.py"""

BUILT_SEASON = """\
# Based on the 40 team schedule posted 2008/04/14.
#  1. The template sets who plays whom and the interleague pairings.
#  2. The season is 51 rounds of series with all 40 teams in each. They were
#     put in a new order for this season, following these rules:
#      - The last 5 rounds are a round robin in every division
#      - Interleague rounds stay in their usual weeks
#      - At least {early} division rounds in the first two weeks
#      - At least {between} rounds between two meetings of the same teams
#  3. Series days and home teams were chosen by a solver to meet the limits
#     above. Several round orders were tried and the one with the best
#     travel was kept.
#  4. Teams were renumbered inside their divisions to rotate the final weekend.
#  5. When one team in an opening series had fewer home openers in earlier
#     seasons, it hosts. If they were level, the one that last hosted longer
#     ago does.
#
# A rebuild can give a different schedule, so this file is the official copy.
#
# Built by make_actuals.py and tested by check_wbf.py"""

HEADER = """\
# 40 team schedule, 162 games
{title}
#
# Designed for the following configuration:
# 2 leagues, each with 4 divisions, each with 5 teams
# Teams 1-20 are league 1 and 21-40 are league 2, five per division in order
#
#
# MATCHUPS (same as the original 2008 schedules)
#
# 56 games in the division (28H/28A)
#  - 14 games against other 4 teams of division (7H/7A)
#
# 90 interdivision games (45H/45A)
#  - 6 games against other 15 teams within league (3H/3A)
#
# 16 interleague games (8H/8A)
#  - 3 games against 4 teams of one division of other league (3H/0A or 0H/3A)
#  - 4 games against the 5th team of that one division of other league (2H/2A)
#
# Each of the four files has a different divisional matchup for interleague
# games. Use one file per year, in order, and every division of one league
# meets every division of the other once in four years.
#
#  file 1     file 2     file 3     file 4
# =======    =======    =======    =======
# L1 v L2    L1 v L2    L1 v L2    L1 v L2
# _______    _______    _______    _______
# D1 v D1    D1 v D2    D1 v D3    D1 v D4
# D2 v D2    D2 v D3    D2 v D4    D2 v D1
# D3 v D3    D3 v D4    D3 v D1    D3 v D2
# D4 v D4    D4 v D1    D4 v D2    D4 v D3
#
# This is file {number}: {pairings}
#
#
# SEASON FINISH
#
# Every team ends with 3 games Mon-Wed, Thursday off, then 3 games Fri-Sun.
#
# In its last 5 series every team plays each of its 4 division rivals once,
# plus one series against another division of its own league. With 5 teams in
# a division one always sits out, so 4 of 5 is the most possible.
# Every team hosts {finish_low} to {finish_high} of those 4 division series, and 2 where possible.
#
# The team that plays outside its division on the final weekend rotates.
# In this file it is team {place} of each division:
#   {outsiders}
#
# Four files cannot cover five teams, so a team is skipped in each cycle of
# four years. Each cycle starts with the team the one before it skipped. Over
# 5 cycles (20 years) every team has 4 turns.
#
#
# HOME AND ROAD BALANCE (limits every team meets)
#
{windows}
#  - Home games minus road games stays within +/-{early_lead} for the first {early_games}
#    games and +/-{lead} after that
#  - No homestands or road trips longer than {stand} games
#  - 81 home and 81 road games
#
# Travel goals, met as far as the limits allow:
#  - Homestands and road trips of at least 2 series
#  - No more than {alternating} series in a row that switch between home and road
#
#
# CALENDAR
#
# No cases of more than {streak} straight days without offday
#
# Interleague play occurs one week in late May and one week in mid-June
# plus at the beginning of a week in late April.  Those earliest games
# are the 4 against the one opponent played that many times and they
# occur in consecutive pairs of games with one pair with each team at home.
#
# All game times set at 7:05pm
#
# Season begins first Monday on or after April 1st
# Season thus ends late September/early October
#
# All-Star Game set for first Tuesday after July 8th
#
#
# HOW THIS FILE WAS BUILT
#
{built}
#
"""


def header(number, cycle, year=None):
    """The comment block for one file. XML comments must not contain a double hyphen."""
    place = (4 * (cycle - 1) + number - 1) % 5 + 1
    title = f'# WBF schedule file {number} of 4, cycle {cycle} of 5'
    if year:
        title = (f'# WBF schedule for the {year} season\n'
                 f'# Generated from wbf_templates/{FILES[number]} by make_actuals.py\n'
                 f'# Template {number} of 4, cycle {cycle} of 5')
    return HEADER.format(
        title=title,
        built=(BUILT_SEASON.format(early=EARLY_DIVISION_ROUNDS, between=MIN_ROUNDS_BETWEEN)
               if year else BUILT_TEMPLATE),
        number=number, cycle=cycle, place=place,
        pairings=', '.join(f'D{d} v D{expected_opponent(number, d)}' for d in range(1, 5)),
        outsiders=', '.join(str(first + place) for first in range(0, 40, 5)),
        windows='\n'.join(f'#  - {low} to {high} of the first {n} games at home'
                          for n, (low, high) in OPENING_HOME_GAMES.items()),
        finish_low=FINISH_HOME_SERIES[0], finish_high=FINISH_HOME_SERIES[1], lead=MAX_LEAD, early_lead=MAX_LEAD_EARLY, early_games=EARLY_GAMES, alternating=TARGET_ALTERNATING,
        stand=LONGEST_STAND, streak=MAX_DAYS_WITHOUT_OFF)


def replace_header(text, number, cycle, year=None):
    block = header(number, cycle, year).replace('\n', '\r\n')
    text, count = re.subn(r'(Start of header comments\r?\n).*?(\r?\nEnd of header comments)',
                          lambda m: m[1] + block + m[2], text, flags=re.S)
    if count != 1:
        raise SystemExit('Could not find the header comments.')
    return text


def write(source, target, games, number, cycle, year=None):
    """Copy a file, replacing its header comments and GAME lines."""
    text = source.read_bytes().decode('iso-8859-1')
    lines = ''.join(f'<GAME day="{d}" time="1905" away="{a}" home="{h}" />\r\n'
                    for d, a, h in sorted(games, key=lambda g: (g[0], g[2])))
    text = re.sub(r'(<GAME day=[^\n]*\n)+', lambda _: lines, text, count=1)
    text = replace_header(text, number, cycle, year)
    target.write_bytes(text.encode('iso-8859-1'))
