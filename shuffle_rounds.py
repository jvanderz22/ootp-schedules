"""Put the 51 rounds of a season in a new order.

A round is one series for all 40 teams, so any order keeps the matchups intact.
Slots are numbered 2 * week, plus 1 for the weekend half.
"""
import math
from itertools import combinations

from check_wbf import MIN_ROUNDS_BETWEEN, EARLY_DIVISION_ROUNDS, EARLY_SLOTS, league, same_division

LONGEST_DIVISION_RUN = 3    # division rounds in a row, as in the original files
LONGEST_DIVISION_GAP = 8    # rounds in a row without one, as in the original files


def shuffle_rounds(rounds, rng, steps=60_000):
    """Return {slot: round} in a new order that meets the rules, or None if the search fails."""
    slots = sorted(rounds)
    place = {slot: i for i, slot in enumerate(slots)}
    finish = slots[-5:]

    def pairs_of(slot, test):
        return {pair for pair in rounds[slot] if test(*pair)}
    division = {s: pairs_of(s, same_division) for s in slots}
    division_rounds = [s for s in slots if division[s]]
    interleague = [s for s in slots if any(league(a) != league(b) for a, b in rounds[s])]
    # The four-game interleague series only fit a Monday-Thursday slot, so that round stays put.
    # The rest trade places with each other and stay in their own weeks.
    four_game = [s for s in interleague if any(len(days) == 4 for days in rounds[s].values())]
    others = [s for s in interleague if s not in four_game]
    order = {s: s for s in four_game}
    order.update(zip(others, rng.sample(others, len(others))))

    # Any five division rounds that cover all 80 division pairs are a round robin.
    finishes = [five for five in combinations(division_rounds, 5)
                if len(set().union(*(division[s] for s in five))) == 80]
    five = rng.choice(finishes)
    order.update(zip(finish, rng.sample(five, 5)))

    free = [s for s in slots if s not in order]
    rest = [s for s in slots if s not in order.values()]
    rng.shuffle(rest)
    order.update(zip(free, rest))

    clash = {(a, b): len(rounds[a].keys() & rounds[b].keys()) for a in slots for b in slots}

    def cost():
        line = [order[s] for s in slots]
        total = sum(clash[line[i], line[j]] for i in range(len(line))
                    for j in range(i + 1, min(i + MIN_ROUNDS_BETWEEN + 1, len(line))))
        is_division = [bool(division[r]) for r in line]
        early = sum(is_division[place[s]] for s in slots if s < EARLY_SLOTS)
        total += 20 * max(0, EARLY_DIVISION_ROUNDS - early)
        run, last = 0, None
        for flag in is_division[:-5] + [None]:
            if flag == last:
                run += 1
                continue
            if last is not None:
                total += 10 * max(0, run - (LONGEST_DIVISION_RUN if last else LONGEST_DIVISION_GAP))
            run, last = 1, flag
        return total

    now = cost()
    for step in range(steps):
        if now == 0:
            return {slot: rounds[order[slot]] for slot in slots}
        heat = 8 * (0.1 / 8) ** (step / steps)
        a, b = rng.sample(free, 2)
        order[a], order[b] = order[b], order[a]
        new = cost()
        if new <= now or rng.random() < math.exp((now - new) / heat):
            now = new
        else:
            order[a], order[b] = order[b], order[a]
    return None
