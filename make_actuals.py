"""Build one schedule file per season, each with its own calendar.

    pip install ortools
    python3 make_actuals.py                                # the next 4 seasons -> wbf_actuals/
    python3 make_actuals.py --years 40                     # the next 40
    python3 make_actuals.py --next                         # only show what would be built next
    python3 make_actuals.py --out wbf_preview              # try it somewhere else first

For each season:
  1. Pick the template, which sets the interleague matchups, and the cycle, which
     sets who is outside their division on the final weekend. 2123 uses template 4
     of cycle 1, 2124 uses template 1 of cycle 2, and so on.
  2. Shuffle the order of the rounds several ways (shuffle_rounds.py).
  3. For each order, solve the days and home teams (rebalance_wbf.py).
     Teams with fewer home openers in the earlier seasons in the folder start at home.
  4. Keep the one with the best travel and check it (check_wbf.py).

The next season is the one after the latest file in the folder, or 2123 if it is
empty, so an interrupted run picks up where it stopped. --first overrides that.

Existing season files are never overwritten. A rebuild can give a different
schedule, so once a season is in use its file is the official copy.
"""
import argparse
import os
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

from check_wbf import (ACTUALS, FILES, TARGET_ALTERNATING, TEMPLATES, check_season, load,
                       longest_alternation, same_division, season_template, stands, team_games)
from rebalance_wbf import (ALTERNATING_COST, SINGLE_SERIES_COST, NoSchedule, choose_days,
                           choose_hosts, find_rounds, relabelling)
from shuffle_rounds import shuffle_rounds
from wbf_files import renumbering, write


FIRST_SEASON = 2123
SEASON_FILES = 'wbf_schedule_[0-9][0-9][0-9][0-9].lsdl'


def opener_history(folder, year):
    """{team: (home openers, last year with one)} from the seasons in the folder before this year."""
    history = {t: (0, 0) for t in range(1, 41)}
    for path in sorted(folder.glob(SEASON_FILES)):
        season = int(path.stem[-4:])
        if season < year:
            for team, log in team_games(load(path)).items():
                if log[0][1]:
                    history[team] = (history[team][0] + 1, season)
    return history


def travel_cost(games):
    """Lower is better: the solver's travel goals, scored on a finished season."""
    cost = 0
    for log in team_games(games).values():
        sizes = stands(log)
        cost += len(sizes) + SINGLE_SERIES_COST * sizes.count(1)
        cost += ALTERNATING_COST * max(0, longest_alternation(log) - TARGET_ALTERNATING)
    return cost


def attempt(seed, year, history, seconds, workers):
    """Build a season. Returns (travel cost, games) or None."""
    number, cycle = season_template(year)
    base = load(TEMPLATES / FILES[1])
    rounds = shuffle_rounds(find_rounds(base, {}), random.Random(seed))
    if rounds is None:
        return None

    # Work out the final team numbers now, so the opener history can be used.
    to_template = relabelling(base, load(TEMPLATES / FILES[number]))
    outsiders = [to_template[t] for pair in rounds[max(rounds)] if not same_division(*pair) for t in pair]
    turn = renumbering(outsiders, 4 * (cycle - 1) + number - 1)
    rounds = {slot: {frozenset(turn[to_template[t]] for t in pair): days for pair, days in pairs.items()}
              for slot, pairs in rounds.items()}
    open_at_home = {min(pair, key=history.get) for pair in rounds[0]
                    if len({history[t] for t in pair}) == 2}
    try:
        hosts = choose_hosts(choose_days(rounds, 15, workers), seconds, workers, open_at_home)
    except NoSchedule:
        return None
    games = sorted((day, sum(pair) - host, host) for (day, pair), host in hosts.items())
    return travel_cost(games), games


def next_season(folder):
    """The year after the latest season file."""
    return max((int(p.stem[-4:]) for p in folder.glob(SEASON_FILES)),
               default=FIRST_SEASON - 1) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--first', type=int, help='first season to build (default: the next one)')
    parser.add_argument('--years', type=int, default=4)
    parser.add_argument('--out', type=Path, default=ACTUALS)
    parser.add_argument('--orders', type=int, default=4, help='round orders to try per season')
    parser.add_argument('--seconds', type=float, default=40, help='search time per order; longer may find less travel')
    parser.add_argument('--next', action='store_true', help='show the next season and stop')
    args = parser.parse_args()
    if args.first is None:
        args.first = next_season(args.out)
    if args.next:
        number, cycle = season_template(args.first)
        print(f'Next: {args.first}, from {FILES[number]}, cycle {cycle}')
        return

    targets = {year: args.out / f'wbf_schedule_{year}.lsdl' for year in range(args.first, args.first + args.years)}
    existing = [str(path) for path in targets.values() if path.exists()]
    if existing:
        raise SystemExit('Already built, not overwriting: ' + ', '.join(existing))
    args.out.mkdir(parents=True, exist_ok=True)

    cores = os.cpu_count() or 4
    at_once = min(args.orders, max(1, cores // 3))
    with ProcessPoolExecutor(at_once) as pool:
        for year, target in targets.items():
            seeds = [year * 100 + i for i in range(args.orders)]
            results = pool.map(attempt, seeds, repeat(year), repeat(opener_history(args.out, year)),
                               repeat(args.seconds), repeat(cores // at_once))
            found = [r for r in results if r]
            if not found:
                raise SystemExit(f'{year}: no round order worked. Try more --orders or --seconds.')
            _, games = min(found)
            sizes = [size for log in team_games(games).values() for size in stands(log)]
            number, cycle = season_template(year)
            source = TEMPLATES / FILES[number]
            problems = check_season(year, games)
            if problems:
                raise SystemExit(f'{year}: built schedule failed its checks: {problems[:3]}')
            write(source, target, games, number, cycle, year)
            print(f'{target.name}  from {source.name}, cycle {cycle}: {len(sizes) / 80:.1f} road trips per team, '
                  f'{sizes.count(1) / len(sizes):.0%} one-series stands, '
                  f'best of {len(found)} orders', flush=True)


if __name__ == '__main__':
    main()
