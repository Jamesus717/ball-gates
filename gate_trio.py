"""1v1v1 maths races: "Factorial Ball vs 30 Fibonacci Balls vs 200 +10 Balls".

Three columns, each a named maths rule. Same idea as the 1v1 (gate_duels.py): the first rule starts
with a single ball, the other two with round crowds. The gates' hits are shaped from the single
ball's counts and tilted towards the early or late gates until the first two finish close; then
the third crowd is the one that finishes nearest the pack. All plain simulation (quick).
batch.py --format trio uses this. The race JSON has the same "duel" block as a 1v1 (names, rules,
short title, voice line) with three entries, so gate_draw and gate_video draw it like a duel.
"""
import math

from gate_duels import AIM, GAP, NICE, TILTS, counts, estimate, make_gates, plural, run
from gate_sim import DT

# display name, what the rule does in words (the same as the 1v1 duels use)
WORDS = {
    "1v1 Factorial": ("Factorial", "x2, x3, x4, x5..."),
    "1v1 Fibonacci": ("Fibonacci", "1, 2, 3, 5, 8, 13..."),
    "1v1 Doubling": ("Doubling", "x2 every gate"),
    "1v1 Tripling": ("Tripling", "x3 every gate"),
    "1v1 Primes": ("Prime", "x2, x3, x5, x7, x11..."),
    "1v1 +1": ("+1", "+1 every gate"),
    "1v1 +10": ("+10", "+10 every gate"),
    "1v1 +100": ("+100", "+100 every gate"),
}
# the lone ball's rule first (starts with 1 ball), then two crowds with slower rules
MATCHUPS = [          # the ones tried out that reliably finish close with lead changes
    ("1v1 Factorial", "1v1 Fibonacci", "1v1 +10"),
    ("1v1 Factorial", "1v1 Tripling", "1v1 Fibonacci"),
    ("1v1 Primes", "1v1 Fibonacci", "1v1 +10"),
    ("1v1 Primes", "1v1 Tripling", "1v1 +100"),
    ("1v1 Tripling", "1v1 Doubling", "1v1 +10"),
    ("1v1 Factorial", "1v1 Doubling", "1v1 +10"),
]
MIN_LEN, MAX_LEN = 18, 42
PACK = 1.5               # 3rd place finishes within this many seconds of the winner
LAST_GAP = 0.04          # ...and at least this far behind 2nd, so the placings aren't a dead heat
CROWDS = 10              # starting crowds tried per column (nearest the lone ball's pace first)


def shape(rules, crowd_b, seed, tilt):
    """Gates for this tilt with the lone ball's race scaled to AIM seconds. (gates, trace a, trace b) or None."""
    a_counts = counts(rules[0], 1)
    scale = 1.0
    for _ in range(4):
        gates = make_gates(a_counts, tilt, scale)
        ta = run(0, rules[0], 1, seed, gates, cap=400, n=3)
        if ta is None:
            return None
        k = AIM / (len(ta) * DT)
        if abs(k - 1) < 0.04:
            break
        scale *= k
    return gates, ta, run(1, rules[1], crowd_b, seed, gates, n=3)


def leaders(traces):
    """How often the leader changes, checked twice a second until the winner finishes."""
    win = min(len(t) for t in traces)
    leader, changes = None, 0
    for s in range(29, win, 30):
        vals = [t[s] for t in traces]
        top = max(vals)
        if vals.count(top) > 1:
            continue
        now = vals.index(top)
        if leader is not None and now != leader:
            changes += 1
        leader = now
    order = sorted(range(len(traces)), key=lambda i: len(traces[i]))
    return changes + (leader is not None and leader != order[0])


def find_trio(rng, tries=4, matchup=None):
    """A close 1v1v1. Returns (spec, seed, gates, trio info for the JSON, info for the log) or None."""
    best = None
    for _ in range(tries):
        m = matchup or rng.choice(MATCHUPS)
        a = counts(m[0], 1)
        tilt0 = rng.uniform(-0.6, 0.6)
        ranked = sorted(NICE, key=lambda n: abs(math.log(estimate(a, counts(m[1], n), tilt0))))
        crowd_b = rng.choice(ranked[:3])
        seed = rng.randrange(10**9)
        aim = round(0.2 / DT) * (-1 if rng.random() < 0.6 else 1)
        slow = round(MAX_LEN * 1.6 / DT)             # b slower than the cap counts as very slow
        diff = lambda r: None if r is None else len(r[1]) - (len(r[2]) if r[2] else slow) - aim
        lo, hi = -1.6, 1.6
        r_lo, r_hi = shape(m, crowd_b, seed, lo), shape(m, crowd_b, seed, hi)
        d_lo, d_hi = diff(r_lo), diff(r_hi)
        if d_lo is None or d_hi is None or (d_lo > 0) == (d_hi > 0):
            continue
        found = None
        for _ in range(TILTS):                       # tilt the gates until a and b finish close
            mid = (lo + hi) / 2
            r = shape(m, crowd_b, seed, mid)
            d = diff(r)
            if d is None:
                break
            gap = abs(d + aim) * DT
            if GAP[0] <= gap <= GAP[1]:
                if found is None or abs(gap - 0.2) < abs(found[2] - 0.2):
                    found = (mid, r, gap)
                if gap <= 0.3:
                    break
            if (d > 0) == (d_lo > 0):
                lo = mid
            else:
                hi = mid
        if not found:
            continue
        tilt, (gates, ta, tb), gap = found
        # third column: the starting crowd that finishes nearest the pack
        c_counts = lambda n: counts(m[2], n)
        ranked_c = sorted(NICE, key=lambda n: abs(math.log(estimate(a, c_counts(n), tilt))))
        for crowd_c in ranked_c[:CROWDS]:
            tc = run(2, m[2], crowd_c, seed, gates, n=3)
            if tc is None:
                continue
            times = sorted([len(ta), len(tb), len(tc)])
            first_gap = (times[1] - times[0]) * DT
            pack = (times[2] - times[0]) * DT
            length = times[2] * DT
            if not (GAP[0] <= first_gap <= GAP[1] and LAST_GAP <= (times[2] - times[1]) * DT and pack <= PACK
                    and MIN_LEN <= length <= MAX_LEN):
                continue
            traces = [ta, tb, tc]
            changes = leaders(traces)
            score = min(changes, 3) - pack - first_gap
            if best is None or score > best[0]:
                win = min(range(3), key=lambda i: len(traces[i]))
                best = (score, m, (1, crowd_b, crowd_c), seed, gates,
                        {"length": round(length, 2), "gap12": round(first_gap, 3), "pack": round(pack, 2),
                         "lead_changes": changes, "winner": win + 1, "tilt": round(tilt, 2)})
        if best and best[-1]["lead_changes"] >= 1:
            break
    if not best:
        return None
    _, m, starts, seed, gates, info = best
    return ([(r, s) for r, s in zip(m, starts)], seed, gates, trio_info(m, starts), info)


def trio_info(m, starts):
    names = [plural(s, WORDS[r][0]) for r, s in zip(m, starts)]
    short = " VS ".join(WORDS[r][0].upper() for r in m)
    spoken = [n.replace("+", "plus ") for n in names]
    return {"title": " vs ".join(names), "names": names, "rules": [WORDS[r][1] for r in m], "short": short,
            "voice": f"{spoken[0]}, versus {spoken[1]}, versus {spoken[2]}! Who wins?"}
