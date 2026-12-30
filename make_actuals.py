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
  4. Keep the one with the fewest road trips and check it (check_wbf.py).

The next season is the one after the latest file in the folder, or 2123 if it is
empty, so an interrupted run picks up where it stopped. --first overrides that.

Existing season files are never overwritten. A rebuild can give a different
schedule, so once a season is in use its file is the official copy.
"""
import argparse
import os
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from check_wbf import (ACTUALS, FILES, TEMPLATES, balance, check_season, load, season_template,
                       team_games)
from rebalance_wbf import NoSchedule, choose_days, choose_hosts, find_rounds, relabelling
from shuffle_rounds import shuffle_rounds
from wbf_files import rotate, write


FIRST_SEASON = 2123


def attempt(seed, seconds, workers):
    """Build a season in template 1's team numbers. Returns (road trips, games) or None."""
    rounds = shuffle_rounds(find_rounds(load(TEMPLATES / FILES[1]), {}), random.Random(seed))
    if rounds is None:
        return None
    try:
        hosts = choose_hosts(choose_days(rounds, 15, workers), seconds, workers)
    except NoSchedule:
        return None
    games = sorted((day, sum(pair) - host, host) for (day, pair), host in hosts.items())
    return sum(balance(log)['trips'] for log in team_games(games).values()), games


def next_season(folder):
    """The year after the latest season file."""
    return max((int(p.stem[-4:]) for p in folder.glob('wbf_schedule_[0-9][0-9][0-9][0-9].lsdl')),
               default=FIRST_SEASON - 1) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--first', type=int, help='first season to build (default: the next one)')
    parser.add_argument('--years', type=int, default=4)
    parser.add_argument('--out', type=Path, default=ACTUALS)
    parser.add_argument('--orders', type=int, default=4, help='round orders to try per season')
    parser.add_argument('--seconds', type=float, default=22, help='search time per order; longer may find less travel')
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
            results = pool.map(attempt, seeds, [args.seconds] * args.orders, [cores // at_once] * args.orders)
            found = [r for r in results if r]
            if not found:
                raise SystemExit(f'{year}: no round order worked. Try more --orders or --seconds.')
            trips, games = min(found)
            number, cycle = season_template(year)
            source = TEMPLATES / FILES[number]
            new = relabelling(load(TEMPLATES / FILES[1]), load(source))
            games = rotate([(d, new[a], new[h]) for d, a, h in games], 4 * (cycle - 1) + number - 1)
            problems = check_season(year, sorted(games))
            if problems:
                raise SystemExit(f'{year}: built schedule failed its checks: {problems[:3]}')
            write(source, target, games, number, cycle, year)
            print(f'{target.name}  from {source.name}, cycle {cycle}: {trips / 40:.1f} road trips per team, '
                  f'best of {len(found)} orders', flush=True)


if __name__ == '__main__':
    main()
