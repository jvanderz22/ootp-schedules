"""Check the four WBF schedule files.

    python3 check_wbf.py                          # check wbf_templates/
    python3 check_wbf.py --actuals                # check the season files in wbf_actuals/
    python3 check_wbf.py --actuals DIR            # check season files in another folder
    python3 check_wbf.py DIR                      # check another folder
    python3 check_wbf.py DIR --teams              # per-team home/road table

Exits 1 if any check fails.

Teams 1-20 are league 1 and 21-40 are league 2, five per division in order.
"""
import argparse
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / 'wbf_templates'
ACTUALS = ROOT / 'wbf_actuals'
TEAMS = range(1, 41)
FILES = {n: f'WBF_SCHEDULE_{n}.lsdl' for n in (1, 2, 3, 4)}
GAME_RE = re.compile(r'<GAME day="(\d+)" time="(\d+)" away="(\d+)" home="(\d+)" />')

# Balance limits. "Lead" is home games minus road games played so far.
OPENING_HOME_GAMES = {10: (3, 7), 20: (7, 13), 30: (12, 18), 40: (17, 23)}
EARLY_GAMES = 40
MAX_LEAD_EARLY = 7       # through the first EARLY_GAMES games
MAX_LEAD = 10            # after that
MAX_STAND = 14           # games in one homestand or road trip (from the file header)
MAX_DAYS_WITHOUT_OFF = 20  # from the file header


# Season files only: rules for the shuffled round order.
MIN_ROUNDS_BETWEEN = 3      # rounds between two meetings of the same teams
EARLY_SLOTS = 4             # half-weeks: the first two weeks
EARLY_DIVISION_ROUNDS = 2
FINISH_HOME_SERIES = (1, 3)  # of the four division series in the last five; the goal is 2
TARGET_ALTERNATING = 4      # series in a row that switch between home and road every time; a goal, not a rule
MAX_OPENER_SPREAD = 2       # most home openers by one team minus fewest, over all seasons
INTERLEAGUE_SLOTS = {6, 14, 15, 20, 21}     # late April, late May, mid-June


def season_template(year):
    """(template number, cycle) for a season. 2123 is template 4 of cycle 1."""
    turn = (year - 2120) % 20
    return turn % 4 + 1, turn // 4 + 1


def league(team):
    return (team - 1) // 20 + 1


def division(team):
    """Division number within the team's league, 1-4."""
    return (team - 1) % 20 // 5 + 1


def load(path):
    """Return [(day, away, home), ...] in file order."""
    text = Path(path).read_bytes().decode('iso-8859-1')
    games = [(int(d), int(a), int(h)) for d, _, a, h in GAME_RE.findall(text)]
    if len(games) != text.count('<GAME '):
        raise ValueError(f'{path}: some GAME lines are not in the expected format')
    return games


def team_games(games):
    """Return {team: [(day, is_home, opponent), ...]} sorted by day."""
    result = defaultdict(list)
    for day, away, home in games:
        result[home].append((day, True, away))
        result[away].append((day, False, home))
    return {t: sorted(result[t]) for t in TEAMS}


def longest(flags):
    """Longest run of equal values, as {value: length}."""
    best, run, last = Counter(), 0, None
    for flag in flags:
        run = run + 1 if flag == last else 1
        last = flag
        best[flag] = max(best[flag], run)
    return best


def balance(log):
    """Home/road balance numbers for one team's season."""
    flags = [is_home for _, is_home, _ in log]
    lead, leads = 0, []
    for is_home in flags:
        lead += 1 if is_home else -1
        leads.append(lead)
    runs = longest(flags)
    return {
        'home': {n: sum(flags[:n]) for n in OPENING_HOME_GAMES},
        'high': max(0, *leads), 'low': min(0, *leads),
        'early': max(map(abs, leads[:EARLY_GAMES])),
        'homestand': runs[True], 'trip': runs[False],
        'trips': sum(1 for i, f in enumerate(flags) if not f and (i == 0 or flags[i - 1])),
    }


def expected_opponent(file_number, div):
    """League 2 division that league 1 division `div` plays in this file."""
    return (div - 1 + file_number - 1) % 4 + 1


def interleague_divisions(games):
    pairs = set()
    for _, away, home in games:
        if league(away) != league(home):
            one, two = sorted((away, home))
            pairs.add((division(one), division(two)))
    return pairs


def check_matchups(number, games):
    """Problems with who plays whom, and when. Empty list means correct."""
    bad = []
    if len(games) != 3240:
        bad.append(f'{len(games)} games, expected 3240')
    if [g[0] for g in games] != sorted(g[0] for g in games):
        bad.append('games are not in day order')
    unknown = {t for g in games for t in g[1:]} - set(TEAMS)
    if unknown:
        return bad + [f'unknown team ids {sorted(unknown)}']
    booked = Counter((day, t) for day, *teams in games for t in teams)
    for (day, team), count in booked.items():
        if count > 1:
            bad.append(f'team {team} plays {count} games on day {day}')

    hosted = Counter((home, away) for _, away, home in games)
    four_game = Counter()
    for a, b in combinations(TEAMS, 2):
        got = (hosted[a, b], hosted[b, a])
        if league(a) == league(b):
            allowed = [(7, 7)] if division(a) == division(b) else [(3, 3)]
        elif division(b) == expected_opponent(number, division(a)):
            allowed = [(3, 0), (0, 3), (2, 2)]
            if got == (2, 2):
                four_game.update((a, b))
        else:
            allowed = [(0, 0)]
        if got not in allowed:
            bad.append(f'teams {a} and {b} host {got[0]}/{got[1]}, expected '
                       + ' or '.join(f'{x}/{y}' for x, y in allowed))

    interleague_home = Counter(h for _, a, h in games if league(a) != league(h))
    for team, log in team_games(games).items():
        home = sum(is_home for _, is_home, _ in log)
        if (home, len(log) - home) != (81, 81):
            bad.append(f'team {team} plays {home} home / {len(log) - home} road, expected 81/81')
        if interleague_home[team] != 8:
            bad.append(f'team {team} has {interleague_home[team]} interleague home games, expected 8')
        if four_game[team] != 1:
            bad.append(f'team {team} has {four_game[team]} four-game interleague opponents, expected 1')
        days = [day for day, _, _ in log]
        streak = longest(day - i for i, day in enumerate(days))
        if max(streak.values(), default=0) > MAX_DAYS_WITHOUT_OFF:
            bad.append(f'team {team} plays {max(streak.values())} days without an off-day')
    return bad


def check_balance(games):
    """Teams whose home/road split goes outside the limits."""
    bad = []
    for team, log in team_games(games).items():
        b = balance(log)
        for n, (low, high) in OPENING_HOME_GAMES.items():
            if not low <= b['home'][n] <= high:
                bad.append(f"team {team}: {b['home'][n]} of first {n} at home, allowed {low}-{high}")
        if b['early'] > MAX_LEAD_EARLY:
            bad.append(f"team {team}: home-minus-road reaches {b['early']} in the first {EARLY_GAMES} games, "
                       f'allowed {MAX_LEAD_EARLY}')
        if max(b['high'], -b['low']) > MAX_LEAD:
            bad.append(f"team {team}: home-minus-road reaches {b['high']:+d}/{b['low']:+d}, "
                       f'allowed +/-{MAX_LEAD}')
        if max(b['homestand'], b['trip']) > MAX_STAND:
            bad.append(f"team {team}: {max(b['homestand'], b['trip'])} straight home or road games, "
                       f'allowed {MAX_STAND}')
    return bad


def check_rotation(all_games):
    """Over the four files every division pairing must come up exactly once."""
    seen = Counter(p for games in all_games.values() for p in interleague_divisions(games))
    return [f'L1 D{a} v L2 D{b} appears in {seen[a, b]} files, expected 1'
            for a in range(1, 5) for b in range(1, 5) if seen[a, b] != 1]


def last_series(log, count=5):
    """The last few series as [(opponent, [days]), ...]."""
    series = []
    for day, _, opponent in log:
        if series and series[-1][0] == opponent:
            series[-1][1].append(day)
        else:
            series.append((opponent, [day]))
    return series[-count:]


def same_division(a, b):
    return (league(a), division(a)) == (league(b), division(b))


def final_weekend_outsiders(games):
    """Teams whose last series is outside their division."""
    return [t for t, log in team_games(games).items() if not same_division(t, log[-1][2])]


def check_finish(games):
    """Everyone ends Mon-Wed, Thursday off, Fri-Sun, and meets all four rivals in the last five series."""
    bad = []
    for team, log in team_games(games).items():
        series = last_series(log)
        if [days for _, days in series[-2:]] != [[176, 177, 178], [180, 181, 182]]:
            bad.append(f'team {team} does not finish 3 games, off-day, 3 games')
        rivals = {o for o, _ in series if same_division(team, o)}
        if len(rivals) != 4:
            bad.append(f'team {team} meets {len(rivals)} of 4 division rivals in its last 5 series')
    return bad


def rounds_of(games):
    """Return {slot: {pair, ...}}. Slots are 2 * week, plus 1 for the weekend half."""
    first = {}
    for day, away, home in games:
        key = ((day - 1) // 7, frozenset((away, home)))
        first[key] = min(first.get(key, 7), (day - 1) % 7)
    rounds = defaultdict(set)
    for (week, pair), weekday in first.items():
        rounds[2 * week + (weekday >= 3)].add(pair)
    return dict(sorted(rounds.items()))


def stands(log):
    """Number of series in each homestand and road trip, in order."""
    result, last = [], None
    for _, is_home, opponent in log:
        if (opponent, is_home) != last:
            if last and last[1] == is_home:
                result[-1] += 1
            else:
                result.append(1)
            last = (opponent, is_home)
    return result


def longest_alternation(log):
    """Most series in a row where the team switches between home and road every time."""
    sizes = stands(log)
    # The last series of one stand, any one-series stands after it, and the first of the next.
    best = run = 1
    for size in sizes[1:]:
        run += 1
        best = max(best, run)
        if size > 1:
            run = 1
    return best


def home_openers(all_games):
    """How many seasons each team starts at home."""
    count = Counter(dict.fromkeys(TEAMS, 0))
    for games in all_games.values():
        count.update(t for t, log in team_games(games).items() if log[0][1])
    return count


def check_openers(all_games):
    count = home_openers(all_games)
    low, high = min(count.values()), max(count.values())
    if high - low <= MAX_OPENER_SPREAD:
        return []
    return [f'home openers range from {low} to {high} per team, allowed a spread of {MAX_OPENER_SPREAD}']


def finish_home_series(log):
    """How many of the division series in a team's last five are at home."""
    team_series = {(o, h) for (o, days) in last_series(log) for day, h, _ in log if day in days}
    rivals = Counter(o for _, _, o in log)
    return sum(h for o, h in team_series if rivals[o] == 14)


def check_rhythm(games):
    """Season files only: home/road split of the finish, rematch spacing, early division play and interleague weeks."""
    bad = []
    low, high = FINISH_HOME_SERIES
    for team, log in team_games(games).items():
        if not low <= finish_home_series(log) <= high:
            bad.append(f'team {team} hosts {finish_home_series(log)} of its last 4 division series, '
                       f'allowed {low}-{high}')
    rounds = rounds_of(games)
    last = {}
    for i, pairs in enumerate(rounds.values()):
        for pair in pairs:
            if i - last.get(pair, -99) <= MIN_ROUNDS_BETWEEN:
                bad.append(f'teams {sorted(pair)} meet again after {i - last[pair] - 1} rounds, '
                           f'expected {MIN_ROUNDS_BETWEEN}')
            last[pair] = i
    for slot, pairs in rounds.items():
        teams = Counter(t for pair in pairs for t in pair)
        if len(pairs) != 20 or len(teams) != 40:
            bad.append(f'half-week {slot} is not one series for every team')
    early = [s for s, pairs in rounds.items() if s < EARLY_SLOTS and any(same_division(*p) for p in pairs)]
    if len(early) < EARLY_DIVISION_ROUNDS:
        bad.append(f'{len(early)} division rounds in the first two weeks, expected {EARLY_DIVISION_ROUNDS}')
    crossing = {s for s, pairs in rounds.items() if any(league(a) != league(b) for a, b in pairs)}
    if crossing != INTERLEAGUE_SLOTS:
        bad.append('interleague play is outside its usual weeks')
    return bad


def check_season(year, games):
    """Every check that applies to one season file."""
    return (check_matchups(season_template(year)[0], games) + check_finish(games)
            + check_balance(games) + check_rhythm(games))


def same_week(games, others):
    """Share of series that fall in the same half-week in both schedules."""
    a, b = rounds_of(games), rounds_of(others)
    return sum(len(a[s] & b.get(s, set())) for s in a) / sum(map(len, a.values()))


def check_final_weekend_rotation(all_games):
    """No team may be the odd one out on the final weekend in more than one file."""
    seen = Counter(t for games in all_games.values() for t in final_weekend_outsiders(games))
    return [f'team {t} is outside its division on the final weekend in {n} files'
            for t, n in sorted(seen.items()) if n > 1]


def summary(games):
    logs = team_games(games).values()
    sizes = [size for log in logs for size in stands(log)]
    choppy = sum(longest_alternation(log) > TARGET_ALTERNATING for log in logs)
    stats = [balance(log) for log in team_games(games).values()]
    lines = [f"first {n:2}: {min(s['home'][n] for s in stats)}-{max(s['home'][n] for s in stats)} at home"
             for n in OPENING_HOME_GAMES]
    lines.append(f"home-minus-road range: {min(s['low'] for s in stats):+d} to {max(s['high'] for s in stats):+d}")
    lines.append(f"longest homestand {max(s['homestand'] for s in stats)}, "
                 f"longest road trip {max(s['trip'] for s in stats)}, "
                 f"average road trips per team {sum(s['trips'] for s in stats) / len(stats):.1f}")
    lines.append(f'one-series homestands and trips: {sizes.count(1) / len(sizes):.0%}')
    lines.append(f'most series in a row switching home/road: {max(map(longest_alternation, logs))} '
                 f'(goal {TARGET_ALTERNATING}, missed by {choppy} teams)')
    finish = Counter(map(finish_home_series, logs))
    lines.append('division series at home in the last five: '
                 + ', '.join(f'{n} for {finish[n]} teams' for n in sorted(finish)))
    return lines


def team_table(games):
    heads = ''.join(f'  H/{n}' for n in OPENING_HOME_GAMES)
    print(f'    team{heads}   high   low  stand  trip')
    for team, log in team_games(games).items():
        b = balance(log)
        print(f'    {team:4}' + ''.join(f'{b["home"][n]:6}' for n in OPENING_HOME_GAMES)
              + f"{b['high']:+7}{b['low']:+6}{b['homestand']:7}{b['trip']:6}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folder', nargs='?', type=Path, default=TEMPLATES)
    parser.add_argument('--actuals', nargs='?', type=Path, const=ACTUALS)
    parser.add_argument('--teams', action='store_true')
    args = parser.parse_args()

    failures = 0

    def report(name, problems):
        nonlocal failures
        failures += len(problems)
        print(f"  {'FAIL' if problems else 'ok  '} {name}" + (f' ({len(problems)})' if problems else ''))
        for problem in problems[:8]:
            print(f'         {problem}')
        if len(problems) > 8:
            print(f'         ... and {len(problems) - 8} more')

    if args.actuals:
        paths = {int(p.stem[-4:]): p for p in sorted(args.actuals.glob('wbf_schedule_*.lsdl'))}
        if not paths:
            parser.error(f'no season files in {args.actuals}')
    else:
        paths = {n: args.folder / name for n, name in FILES.items()}
    all_games = {key: load(path) for key, path in paths.items()}
    for key, games in all_games.items():
        number = season_template(key)[0] if args.actuals else key
        print(paths[key].name + '  ' + ', '.join(f'D{a} v D{b}' for a, b in sorted(interleague_divisions(games))))
        report('matchups', check_matchups(number, games))
        report('season finish', check_finish(games))
        report('home/road balance', check_balance(games))
        if args.actuals:
            report('season rhythm', check_rhythm(games))
        for line in summary(games):
            print(f'         {line}')
        print(f"         outside division on final weekend: {', '.join(map(str, final_weekend_outsiders(games)))}")
        if args.actuals and key - 1 in all_games:
            print(f'         series in the same half-week as {key - 1}: {same_week(games, all_games[key - 1]):.0%}')
        if args.teams:
            team_table(games)
    # Any four files in a row must cover every pairing with no repeat odd team out.
    keys = sorted(all_games)
    for start in range(max(1, len(keys) - 3)):
        group = {k: all_games[k] for k in keys[start:start + 4]}
        print(f'Files {min(group)}-{max(group)}')
        report('interleague rotation', check_rotation(group))
        report('final weekend rotation', check_final_weekend_rotation(group))
    if args.actuals:
        print('All seasons')
        report('home openers', check_openers(all_games))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
