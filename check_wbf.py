"""Check the four WBF schedule files.

    python3 check_wbf.py                          # check wbf_schedules/
    python3 check_wbf.py DIR                      # check another folder
    python3 check_wbf.py DIR --baseline ORIG_DIR  # also prove DIR only changed who hosts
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
TEAMS = range(1, 41)
FILES = {n: f'WBF_SCHEDULE_{n}.lsdl' for n in (1, 2, 3, 4)}
GAME_RE = re.compile(r'<GAME day="(\d+)" time="(\d+)" away="(\d+)" home="(\d+)" />')

# Balance limits. "Lead" is home games minus road games played so far.
OPENING_HOME_GAMES = {10: (3, 7), 20: (7, 13), 30: (12, 18), 40: (17, 23)}
MAX_LEAD = 7
MAX_STAND = 14           # games in one homestand or road trip (from the file header)
MAX_DAYS_WITHOUT_OFF = 20  # from the file header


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


def check_baseline(games, original):
    """Same two teams on the same day. Season splits may differ only where an
    interleague pair meets in a single 3-game series, which can change parks."""
    bad = []
    if (Counter((d, frozenset(t)) for d, *t in games)
            != Counter((d, frozenset(t)) for d, *t in original)):
        bad.append('a matchup or date differs from the baseline')
    now, before = (Counter((h, a) for _, a, h in g) for g in (games, original))
    for a, b in combinations(TEAMS, 2):
        new, old = (now[a, b], now[b, a]), (before[a, b], before[b, a])
        moved = league(a) != league(b) and sorted(new) == sorted(old) == [0, 3]
        if new != old and not moved:
            bad.append(f'teams {a} and {b} host {new[0]}/{new[1]}, baseline {old[0]}/{old[1]}')
    return bad


def check_text(path, original_path):
    """Everything in the file except GAME lines must match the baseline byte for byte."""
    def rest(p):
        return [l for l in Path(p).read_bytes().split(b'\n') if b'<GAME ' not in l]
    return [] if rest(path) == rest(original_path) else ['header or non-game text differs from the baseline']


def summary(games):
    stats = [balance(log) for log in team_games(games).values()]
    lines = [f"first {n:2}: {min(s['home'][n] for s in stats)}-{max(s['home'][n] for s in stats)} at home"
             for n in OPENING_HOME_GAMES]
    lines.append(f"home-minus-road range: {min(s['low'] for s in stats):+d} to {max(s['high'] for s in stats):+d}")
    lines.append(f"longest homestand {max(s['homestand'] for s in stats)}, "
                 f"longest road trip {max(s['trip'] for s in stats)}, "
                 f"average road trips per team {sum(s['trips'] for s in stats) / len(stats):.1f}")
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
    parser.add_argument('folder', nargs='?', type=Path, default=ROOT / 'wbf_schedules')
    parser.add_argument('--baseline', type=Path)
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

    all_games = {n: load(args.folder / name) for n, name in FILES.items()}
    for number, games in all_games.items():
        print(FILES[number] + '  ' + ', '.join(f'D{a} v D{b}' for a, b in sorted(interleague_divisions(games))))
        report('matchups', check_matchups(number, games))
        if args.baseline:
            original = args.baseline / FILES[number]
            report('only hosts changed from baseline',
                   check_baseline(games, load(original)) + check_text(args.folder / FILES[number], original))
        report('home/road balance', check_balance(games))
        for line in summary(games):
            print(f'         {line}')
        if args.teams:
            team_table(games)
    print('All four files')
    report('interleague rotation', check_rotation(all_games))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
