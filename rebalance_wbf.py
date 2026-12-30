"""Build the WBF schedules from the legacy files.

    pip install ortools
    python3 rebalance_wbf.py              # legacy/ -> rebalanced/ (inside wbf_templates/)
    python3 rebalance_wbf.py --cycle 2    # files for the next four years, see below

What changes from the legacy files:
  1. Finish. The season is 51 rounds with all 40 teams in each. Rounds trade
     places so the last five are a round robin inside every division: each team
     plays its four rivals once and one other opponent once. (Five teams can't
     all pair up, so four out of five is the most possible.) The last two rounds
     are Mon-Wed and Fri-Sun with Thursday off for everyone.
  2. Dates. Series days are adjusted to fit, with as few changes as possible.
  3. Hosts are chosen again to stay within the balance limits in check_wbf.py,
     with as few home/road switches and one-series stands as the solver finds.
Who plays whom, and how often, does not change.

The team outside its division on the final weekend rotates. File 1 uses the first
team of each division, file 2 the second, and so on. Four files can't cover five
teams, so --cycle 2 starts with the fifth team, then the first, and so on.
Cycles 1-5 together are 20 years in which every team takes a turn four times.
"""
import argparse
from collections import defaultdict
from pathlib import Path

from ortools.sat.python import cp_model

from check_wbf import (FILES, MAX_DAYS_WITHOUT_OFF, TARGET_ALTERNATING, MAX_LEAD, MAX_LEAD_EARLY,
                       EARLY_GAMES, FINISH_HOME_SERIES, OPENING_HOME_GAMES, ROOT, TEAMS,
                       division, league, load, team_games)
from wbf_files import LONGEST_STAND, rotate, write

LAST_DAY = 182

# Goals, as costs next to 1 for each home/road switch. The limits always come first.
SINGLE_SERIES_COST = 2  # a homestand or trip of one series
ALTERNATING_COST = 10   # switching for more than TARGET_ALTERNATING series in a row
UNEVEN_FINISH_COST = 2  # hosting 1 or 3 of the last four division series instead of 2

# Rounds are numbered 2 * week, plus 1 for the weekend half. {slot: legacy round}
# Chosen from every order of the closest round robin to keep rematches spread out.
MOVED_ROUNDS = {47: 50, 48: 49, 49: 51, 50: 35, 51: 1, 1: 47, 35: 48}

MIDWEEK = [(0, 1, 2), (1, 2, 3), (0, 1, 2, 3)]   # Monday is 0
WEEKEND = [(4, 5, 6), (3, 4, 5, 6)]


def same_division(pair):
    return len({(league(t), division(t)) for t in pair}) == 1


class NoSchedule(Exception):
    """The solver found nothing within the limits."""


def find_rounds(games, moved=MOVED_ROUNDS):
    """Return {slot: {pair: weekdays}}, with the moved rounds in their new slots."""
    meetings = defaultdict(list)
    for day, away, home in games:
        meetings[(day - 1) // 7, frozenset((away, home))].append((day - 1) % 7)
    rounds = defaultdict(dict)
    for (week, pair), days in meetings.items():
        rounds[2 * week + (min(days) >= 3)][pair] = tuple(sorted(days))
    return {slot: rounds[moved.get(slot, slot)] for slot in sorted(rounds)}


def run(model, seconds, what, workers=0):
    """Solve. workers=0 uses every core."""
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = workers
    solver.parameters.max_time_in_seconds = seconds
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise NoSchedule(f'No {what} found within the limits ({solver.status_name(status)}).')
    return solver


def choose_days(rounds, seconds, workers=0):
    """Pick the days of every series. Returns [(days, pair), ...] in date order."""
    model = cp_model.CpModel()
    picks = {}
    playing = defaultdict(list)     # (team, day) -> choices that use that day
    long_series = defaultdict(list)
    kept = []
    last = max(rounds)
    for slot, pairs in rounds.items():
        for pair, old in pairs.items():
            options = WEEKEND if slot % 2 else MIDWEEK
            if slot >= last - 1:
                options = options[:1]           # everyone Mon-Wed, then everyone Fri-Sun
            elif not same_division(pair):
                # Four-game interleague series are two and two; leave them alone.
                options = [old] if len(old) == 4 else [o for o in options if len(o) == 3]
            for days in options:
                pick = picks[slot, pair, days] = model.new_bool_var('')
                for day in days:
                    for team in pair:
                        playing[team, slot // 2 * 7 + day + 1].append(pick)
                if len(days) == 4 and same_division(pair):
                    long_series[pair].append(pick)
                if days == old:
                    kept.append(pick)
            model.add_exactly_one(picks[slot, pair, days] for days in options)
    for pair_picks in long_series.values():
        model.add(sum(pair_picks) == 2)         # 4 + 4 + 3 + 3 = 14 games
    for team in TEAMS:
        for day in range(1, LAST_DAY + 1):
            model.add_at_most_one(playing[team, day])
        for start in range(1, LAST_DAY - MAX_DAYS_WITHOUT_OFF + 1):
            window = range(start, start + MAX_DAYS_WITHOUT_OFF + 1)
            model.add(sum(p for day in window for p in playing[team, day]) <= MAX_DAYS_WITHOUT_OFF)
    model.maximize(sum(kept))
    solver = run(model, seconds, 'set of dates', workers)

    series = []
    for (slot, pair, days), pick in picks.items():
        if solver.value(pick):
            dates = [slot // 2 * 7 + day + 1 for day in days]
            split = len(days) == 4 and not same_division(pair)
            series += [(dates[:2], pair), (dates[2:], pair)] if split else [(dates, pair)]
    return sorted(series, key=lambda s: s[0][0])


def choose_hosts(series, seconds, workers=0, open_at_home=()):
    """Return {(day, pair): host} within the balance limits. Teams in open_at_home host their first series."""
    model = cp_model.CpModel()
    # True when the lower-numbered team hosts the series.
    low_hosts = [model.new_bool_var('') for _ in series]

    def at_home(i, team):
        return low_hosts[i] if team == min(series[i][1]) else 1 - low_hosts[i]

    # Equal-length series between two teams come in twos: one at each park.
    groups = defaultdict(list)
    for i, (days, pair) in enumerate(series):
        groups[pair, len(days)].append(i)
    for group in groups.values():
        if len(group) == 2:
            model.add(low_hosts[group[0]] + low_hosts[group[1]] == 1)
    one_offs = {group[0] for group in groups.values() if len(group) == 1}

    switches, singles, overs, uneven = [], [], [], []
    for team in TEAMS:
        mine = [i for i, (_, pair) in enumerate(series) if team in pair]
        # Four single interleague series: host two.
        model.add(sum(at_home(i, team) for i in mine if i in one_offs) == 2)

        if team in open_at_home:
            model.add(at_home(mine[0], team) == 1)

        # Share out the closing division series: 1 to 3 at home, and 2 if possible.
        closing = sum(at_home(i, team) for i in mine[-5:] if same_division(series[i][1]))
        model.add_linear_constraint(closing, *FINISH_HOME_SERIES)
        off = model.new_int_var(0, 4, '')
        model.add(off >= closing - 2)
        model.add(off >= 2 - closing)
        uneven.append(off)

        mine_switches = []
        played = home_games = 0
        for k, i in enumerate(mine):
            size, home = len(series[i][0]), at_home(i, team)
            for n, (low, high) in OPENING_HOME_GAMES.items():
                if played < n <= played + size:
                    model.add_linear_constraint(home_games + home * (n - played), low, high)
            if played < EARLY_GAMES < played + size:
                # The early limit runs out partway through this series.
                part = EARLY_GAMES - played
                model.add_linear_constraint(2 * (home_games + home * part) - EARLY_GAMES,
                                            -MAX_LEAD_EARLY, MAX_LEAD_EARLY)
            home_games += home * size
            played += size
            lead = MAX_LEAD_EARLY if played <= EARLY_GAMES else MAX_LEAD
            model.add_linear_constraint(2 * home_games - played, -lead, lead)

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
                switch = model.new_bool_var('')
                model.add(switch >= home - before)
                model.add(switch >= before - home)
                mine_switches.append(switch)
        for k in range(len(mine_switches) - TARGET_ALTERNATING + 1):
            over = model.new_bool_var('')
            model.add(sum(mine_switches[k:k + TARGET_ALTERNATING]) <= TARGET_ALTERNATING - 1 + over)
            overs.append(over)
        switches += mine_switches
        # A switch on both sides of a series makes it a one-series stand.
        for before, after in zip([1] + mine_switches, mine_switches + [1]):
            single = model.new_bool_var('')
            model.add(single >= before + after - 1)
            singles.append(single)
    # Finding any answer is much quicker without goals, so do that first and improve on it.
    # Start from one without long home/road switching if possible: it is slow to remove later.
    try:
        smooth = model.clone()
        smooth.add(sum(smooth.get_bool_var_from_proto_index(over.index) for over in overs) == 0)
        first = run(smooth, seconds, 'set of hosts', workers)
    except NoSchedule:
        first = run(model, seconds, 'set of hosts', workers)
    for i, variable in enumerate(low_hosts):
        model.add_hint(variable, first.value(variable))
    model.minimize(sum(switches) + SINGLE_SERIES_COST * sum(singles) + ALTERNATING_COST * sum(overs)
                   + UNEVEN_FINISH_COST * sum(uneven))
    solver = run(model, seconds, 'set of hosts', workers)
    return {(day, pair): min(pair) if solver.value(low_hosts[i]) else max(pair)
            for i, (days, pair) in enumerate(series) for day in days}


def relabelling(source, target):
    """Team mapping that turns one legacy file into another, matched on home/away dates."""
    def prints(games):
        return {t: tuple((d, h) for d, h, _ in log) for t, log in team_games(games).items()}
    lookup = {v: t for t, v in prints(target).items()}
    mapping = {t: lookup.get(v) for t, v in prints(source).items()}
    if {(d, mapping[a], mapping[h]) for d, a, h in source} != set(target):
        raise SystemExit('The source files are not renumbered copies of each other.')
    return mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', type=Path, default=ROOT / 'wbf_templates' / 'legacy')
    parser.add_argument('--out', type=Path, default=ROOT / 'wbf_templates' / 'rebalanced')
    parser.add_argument('--cycle', type=int, choices=range(1, 6), default=1)
    parser.add_argument('--seconds', type=float, default=45, help='host search time; longer may find less travel')
    args = parser.parse_args()
    if args.out.resolve() == args.source.resolve():
        parser.error('--out must not be the source folder')

    originals = {n: load(args.source / name) for n, name in FILES.items()}
    series = choose_days(find_rounds(originals[1]), 20)
    hosts = choose_hosts(series, args.seconds)
    games = [(day, sum(pair) - host, host) for (day, pair), host in hosts.items()]
    args.out.mkdir(parents=True, exist_ok=True)
    for number, name in FILES.items():
        new = relabelling(originals[1], originals[number])
        year = 4 * (args.cycle - 1) + number - 1
        renumbered = rotate([(d, new[a], new[h]) for d, a, h in games], year)
        write(args.source / name, args.out / name, renumbered, number, args.cycle)
        print(f'wrote {args.out / name}')


if __name__ == '__main__':
    try:
        main()
    except NoSchedule as error:
        raise SystemExit(str(error))
