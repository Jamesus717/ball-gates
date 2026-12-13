"""1v1 maths races: "Factorial Ball vs 30 Fibonacci Balls".

Two wide columns. Column 1 starts with 1 ball (2 for squaring) and a fast-growing rule, column 2
starts with a round number of balls and a slower rule. Every broken gate applies the rule, and the
popup shows the maths ("x5 = 120"). The story: the big crowd storms the first gates, the single
ball's rule snowballs late. Who actually wins depends on the seed.

The gates' hits are made for each matchup (the normal 10 ... 100,000 would take a single ball
minutes): first shaped from the single ball's counts so its race lasts about AIM seconds, then
tilted towards the early or late gates until the two columns finish close. All of it is plain
simulation, no drawing, so it's quick. batch.py --format duel uses this.
"""
import math

from gate_sim import DT, GATES, Lane, apply_rule, RULE_BY_NAME

# (left name, left rule, left start, right name, right rule, left rule in words, right rule in words)
MATCHUPS = [
    ("Factorial", "1v1 Factorial", 1, "Fibonacci", "1v1 Fibonacci", "x2, x3, x4, x5...", "1, 2, 3, 5, 8, 13..."),
    ("Doubling", "1v1 Doubling", 1, "+1", "1v1 +1", "x2 every gate", "+1 every gate"),
    ("Prime", "1v1 Primes", 1, "Doubling", "1v1 Doubling", "x2, x3, x5, x7, x11...", "x2 every gate"),
    ("Tripling", "1v1 Tripling", 1, "Doubling", "1v1 Doubling", "x3 every gate", "x2 every gate"),
    ("Tripling", "1v1 Tripling", 1, "+10", "1v1 +10", "x3 every gate", "+10 every gate"),
    ("Factorial", "1v1 Factorial", 1, "Doubling", "1v1 Doubling", "x2, x3, x4, x5...", "x2 every gate"),
    ("Prime", "1v1 Primes", 1, "Fibonacci", "1v1 Fibonacci", "x2, x3, x5, x7, x11...", "1, 2, 3, 5, 8, 13..."),
    # added 2026-12-11 (2 duels a day): each found a close race for 4-6 of 6 seeds
    ("Prime", "1v1 Primes", 1, "Tripling", "1v1 Tripling", "x2, x3, x5, x7, x11...", "x3 every gate"),
    ("Prime", "1v1 Primes", 1, "+10", "1v1 +10", "x2, x3, x5, x7, x11...", "+10 every gate"),
    ("Prime", "1v1 Primes", 1, "+100", "1v1 +100", "x2, x3, x5, x7, x11...", "+100 every gate"),
    ("Tripling", "1v1 Tripling", 1, "Fibonacci", "1v1 Fibonacci", "x3 every gate", "1, 2, 3, 5, 8, 13..."),
    ("Doubling", "1v1 Doubling", 1, "Fibonacci", "1v1 Fibonacci", "x2 every gate", "1, 2, 3, 5, 8, 13..."),
]
# round starting crowds for the right-hand column: titles read "vs 50 Fibonacci Balls", not "vs 47"
NICE = sorted({int(m * 10 ** e) for e in range(0, 8) for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5)
               if 2 <= m * 10 ** e <= 5 * 10 ** 7 and m * 10 ** e == int(m * 10 ** e)})
AIM = 28.0                 # seconds the single ball's race should last
MIN_LEN, MAX_LEN = 18, 42
GAP = (0.04, 0.6)          # 1st and 2nd finish this far apart (seconds)
TILTS = 12                 # steps of the early/late gate search
A_WINS = 0.65              # share of races aimed at the lone ball winning


def plural(n, name):
    return f"{name} Ball" if n == 1 else f"{n:,} {name} Balls"


def counts(rule, start):
    """Balls before each gate."""
    out, n, f = [], start, RULE_BY_NAME[rule][2]
    for g in range(GATES):
        out.append(n)
        n = apply_rule(f, n, g + 1)
    return out


def make_gates(a_counts, tilt, scale):
    """Gate hits from the single ball's counts: each gate takes it about the same time, leaning
    towards the late gates for tilt > 0 and the early ones for tilt < 0."""
    gates = []
    for g, c in enumerate(a_counts):
        lean = math.exp(tilt * (g - (GATES - 1) / 2) / ((GATES - 1) / 2))
        gates.append({"type": "normal", "hits": max(2, round(c * lean * scale)), "bounce": 1.0, "width": 1.0})
    return gates


def run(i, rule, start, seed, gates, cap=MAX_LEN * 1.6, n=2):
    """Progress trace of one column on its own (as in batch.lane_run), or None if slower than cap.
    n: columns in the race (2 = 1v1, 3 = 1v1v1), which sets the column width and ball size."""
    lane, trace, events = Lane(i, rule, start, seed, gates, n=n), [], []
    while lane.done_at is None:
        t = (len(trace) + 1) * DT
        if t > cap:
            return None
        lane.step(t, events)
        trace.append(lane.progress())
    return trace


def estimate(a, b, tilt):
    """Analytic finish time of b over a (hit rate is proportional to the count), for picking a crowd size."""
    hits = [g["hits"] for g in make_gates(a, tilt, 1.0)]
    return sum(h / max(1, c) for h, c in zip(hits, b)) / sum(h / max(1, c) for h, c in zip(hits, a))


def shape(m, crowd, seed, tilt):
    """Gates for this tilt with the single ball's race scaled to AIM seconds. (gates, trace a, trace b)."""
    a_counts = counts(m[1], m[2])
    scale = 1.0
    for _ in range(4):                                   # race time is about proportional to the hits
        gates = make_gates(a_counts, tilt, scale)
        ta = run(0, m[1], m[2], seed, gates, cap=400)
        if ta is None:
            return None
        k = AIM / (len(ta) * DT)
        if abs(k - 1) < 0.04:
            break
        scale *= k
    tb = run(1, m[4], crowd, seed, gates)
    return gates, ta, tb


def lead_changes(ta, tb):
    """How often the leader changes, checked twice a second until the winner finishes."""
    leader, changes = None, 0
    for s in range(29, min(len(ta), len(tb)), 30):
        if ta[s] == tb[s]:
            continue
        now = 0 if ta[s] > tb[s] else 1
        if leader is not None and now != leader:
            changes += 1
        leader = now
    winner = 0 if len(ta) < len(tb) else 1
    return changes + (leader is not None and leader != winner)      # overtaken in the last half second


def find_duel(rng, tries=6, matchup=None):
    """A close 1v1. Returns (spec, seed, gates, duel info for the JSON, info for the log) or None."""
    best = None
    for _ in range(tries):
        m = matchup or rng.choice(MATCHUPS)
        a = counts(m[1], m[2])
        tilt0 = rng.uniform(-0.6, 0.6)
        ranked = sorted(NICE, key=lambda n: abs(math.log(estimate(a, counts(m[4], n), tilt0))))
        crowd = rng.choice(ranked[:3])
        seed = rng.randrange(10**9)
        # tilt the gates until the two finish close: find a sign change of (time a - time b - aim).
        # Mostly aim for the lone ball to win by a nose (the comeback), sometimes for the crowd to hold on
        aim = round(0.2 / DT) * (-1 if rng.random() < A_WINS else 1)
        diff = lambda r: None if r is None or r[2] is None else len(r[1]) - len(r[2]) - aim
        lo, hi = -1.6, 1.6
        r_lo, r_hi = shape(m, crowd, seed, lo), shape(m, crowd, seed, hi)
        d_lo, d_hi = diff(r_lo), diff(r_hi)
        if d_lo is None or d_hi is None or (d_lo > 0) == (d_hi > 0):
            continue
        found = None
        for _ in range(TILTS):
            mid = (lo + hi) / 2
            r = shape(m, crowd, seed, mid)
            d = diff(r)
            if d is None:
                break
            gap = abs(d + aim) * DT
            if GAP[0] <= gap <= GAP[1]:
                if found is None or abs(gap - 0.2) < abs(found[3] - 0.2):
                    found = (mid, r, d, gap)
                if gap <= 0.3:
                    break
            if (d > 0) == (d_lo > 0):
                lo = mid
            else:
                hi = mid
        if not found:
            continue
        tilt, (gates, ta, tb), d, gap = found
        d += aim
        length = max(len(ta), len(tb)) * DT
        if not MIN_LEN <= length <= MAX_LEN:
            continue
        changes = lead_changes(ta, tb)
        score = min(changes, 3) - gap * 2
        if best is None or score > best[0]:
            best = (score, m, crowd, seed, gates, {"length": round(length, 2), "gap12": round(gap, 3),
                                                  "lead_changes": changes, "winner": 1 if d < 0 else 2,
                                                  "tilt": round(tilt, 2)})
        if changes >= 1:
            break
    if not best:
        return None
    _, m, crowd, seed, gates, info = best
    return (spec_of(m, crowd), seed, gates, duel_info(m, crowd), info)


def spec_of(m, crowd):
    return [(m[1], m[2]), (m[4], crowd)]


def duel_info(m, crowd):
    left, right = plural(m[2], m[0]), plural(crowd, m[3])
    title = f"{left} vs {right}"
    return {"title": title, "names": [left, right], "rules": [m[5], m[6]],
            "short": f"{m[0]} vs {m[3]}".upper(),
            "voice": f"{left.replace('+', 'plus ')}, versus {right.replace('+', 'plus ')}! Who wins?"}
