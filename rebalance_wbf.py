"""Rebalance home and road games in the WBF schedules.

    pip install ortools
    python3 rebalance_wbf.py     # wbf_schedules/legacy/ -> wbf_schedules/rebalanced/

Only the host of a series ever changes. Dates, opponents and off-days stay put.
  * Two teams that meet in equal-length series, one hosted by each, may trade
    which one each team hosts. Their season split stays the same.
  * A three-game interleague series, the only one between those two teams, may
    move to the other park as long as every team still hosts two of its four.

The four files are one schedule with teams renumbered inside their divisions,
so the solver runs on file 1 and the result is carried over to the others.
Limits come from check_wbf.py; within them the solver looks for the least travel.
"""
import argparse
import re
from collections import defaultdict
from pathlib import Path

from ortools.sat.python import cp_model

from check_wbf import FILES, MAX_LEAD, OPENING_HOME_GAMES, ROOT, TEAMS, load, team_games

LONGEST_STAND = 13  # games; the original files allow 14


def find_series(games):
    """Return [[days, away, home], ...]; a series is one pair, one host, no long gap."""
    by_pair = defaultdict(list)
    for day, away, home in games:
        by_pair[frozenset((away, home))].append((day, away, home))
    series = []
    for meetings in by_pair.values():
        current = None
        for day, away, home in sorted(meetings):
            if current and current[2] == home and day - current[0][-1] <= 2:
                current[0].append(day)
            else:
                current = [[day], away, home]
                series.append(current)
    return series


def find_swaps(series):
    """Pairs of series indexes that can trade hosts."""
    groups = defaultdict(list)
    for i, (days, away, home) in enumerate(series):
        groups[frozenset((away, home)), len(days)].append(i)
    return [(i, j) for g in groups.values() for i in g for j in g
            if i < j and series[i][1] != series[j][1]]


def solve(games, seconds):
    """Return {(day, pair of teams): host} within the limits."""
    series = find_series(games)
    swaps = find_swaps(series)
    swappable = {i for pair in swaps for i in pair}
    model = cp_model.CpModel()
    # True when the lower-numbered team hosts the series.
    low_hosts = [model.new_bool_var('') for _ in series]

    def at_home(i, team):
        return low_hosts[i] if team == min(series[i][1:]) else 1 - low_hosts[i]

    for i, j in swaps:
        model.add(low_hosts[i] + low_hosts[j] == 1)

    changes = []
    for team in TEAMS:
        mine = sorted((i for i, s in enumerate(series) if team in s[1:]), key=lambda i: series[i][0][0])
        one_offs = [i for i in mine if i not in swappable]
        model.add(sum(at_home(i, team) for i in one_offs) == sum(series[i][2] == team for i in one_offs))

        played = home_games = 0
        for k, i in enumerate(mine):
            size, home = len(series[i][0]), at_home(i, team)
            for n, (low, high) in OPENING_HOME_GAMES.items():
                if played < n <= played + size:
                    model.add_linear_constraint(home_games + home * (n - played), low, high)
            home_games += home * size
            played += size
            model.add_linear_constraint(2 * home_games - played, -MAX_LEAD, MAX_LEAD)

            # The shortest stretch from here that is over the limit can't be all home or all road.
            stretch, length = [], 0
            for j in mine[k:]:
                stretch.append(at_home(j, team))
                length += len(series[j][0])
                if length > LONGEST_STAND:
                    model.add_linear_constraint(sum(stretch), 1, len(stretch) - 1)
                    break
            if k:
                before = at_home(mine[k - 1], team)
                change = model.new_bool_var('')
                model.add(change >= home - before)
                model.add(change >= before - home)
                changes.append(change)
    model.minimize(sum(changes))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise SystemExit(f'No schedule found within the limits ({solver.status_name(status)}).')
    return {(day, frozenset(s[1:])): min(s[1:]) if solver.value(low_hosts[i]) else max(s[1:])
            for i, s in enumerate(series) for day in s[0]}


def relabelling(source, target):
    """Team mapping that turns one file into another, matched on when each team is home/away."""
    def prints(games):
        return {t: tuple((d, h) for d, h, _ in log) for t, log in team_games(games).items()}
    lookup = {v: t for t, v in prints(target).items()}
    mapping = {t: lookup.get(v) for t, v in prints(source).items()}
    if {(d, mapping[a], mapping[h]) for d, a, h in source} != set(target):
        raise SystemExit('The files are no longer renumbered copies of each other; start from the originals.')
    return mapping


def write(source, target, hosts):
    """Copy a file, changing only the away/home numbers on GAME lines."""
    def fix(match):
        day, middle, away, home = int(match[1]), match[2], int(match[3]), int(match[4])
        new_home = hosts[day, frozenset((away, home))]
        new_away = away if new_home == home else home
        return f'<GAME day="{day}"{middle}away="{new_away}" home="{new_home}"'
    text = source.read_bytes().decode('iso-8859-1')
    text = re.sub(r'<GAME day="(\d+)"( time="\d+" )away="(\d+)" home="(\d+)"', fix, text)
    target.write_bytes(text.encode('iso-8859-1'))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', type=Path, default=ROOT / 'wbf_schedules' / 'legacy')
    parser.add_argument('--out', type=Path, default=ROOT / 'wbf_schedules' / 'rebalanced')
    parser.add_argument('--seconds', type=float, default=50, help='search time; longer may find less travel')
    args = parser.parse_args()
    if args.out.resolve() == args.source.resolve():
        parser.error('--out must not be the source folder')

    originals = {n: load(args.source / name) for n, name in FILES.items()}
    hosts = solve(originals[1], args.seconds)
    args.out.mkdir(parents=True, exist_ok=True)
    for number, name in FILES.items():
        new = relabelling(originals[1], originals[number])
        mapped = {(day, frozenset(new[t] for t in pair)): new[h] for (day, pair), h in hosts.items()}
        write(args.source / name, args.out / name, mapped)
        print(f'wrote {args.out / name}')


if __name__ == '__main__':
    main()
