"""Make Shorts with no clicking: find exciting races, render them, write titles.

    python batch.py               # 3 videos into queue/
    python batch.py --count 5

Every column starts with a similar number of balls (within 10%). For each try it
times a batch of random rules from that start, picks 2 or 3 front-runners that
finish close together plus slower rules for the other columns, nudges the
front-runners' starting balls (still within 10%) so they finish even closer,
simulates the race without drawing (fast), keeps the most exciting one,
renders it to MP4 with gate_video.py and writes a .meta.json next to it with
the title, description and tags. upload.py then posts everything in queue/.

"Exciting" = a tight finish between the front-runners + the lead changing hands.
The video opens with "pick 1, 2, 3 or 4" and a 3-2-1 countdown (gate_video.py).
No AI anywhere: titles come from the templates below.
"""
import argparse
import json
import math
import os
import random
from datetime import datetime

import gate_video
from gate_rules import RULES
from gate_sim import DT, GATE_HITS, GATES, Lane, Race

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "queue")

MIN_LEN, MAX_LEN = 15, 50     # seconds of racing we want (video adds ~3.5 s for the placings)

TITLES = [
    "Pick 1, 2, 3 or 4: which one wins?",
    "Pick a number. Which one breaks every gate first?",
    "1, 2, 3 or 4? Pick before the balls drop!",
    "Which number wins? {a} vs {b} vs {c} vs {d}",
    "Pick your column: {a}, {b}, {c} or {d}?",
]
START_MIN, START_MAX = 40, 600   # every column starts near the same random count in this range
JITTER = 0.10                    # front-runners may start up to 10% off it
CLOSE = 3.0                      # seconds: how close the front-runners must finish before nudging
DESCRIPTION = """Four columns of balls race down through 6 gates. Every bounce knocks hits off the gate. When a gate breaks, the column's maths rule changes how many balls it has.

{lanes}

Which number did you pick? Comment it before the end!

#shorts #maths #satisfying #simulation #ballrace"""
TAGS = ["ball race", "maths", "math", "satisfying", "simulation", "which wins", "shorts"]


def lane_time(i, name, start, seed, cap):
    """Finish time of one column on its own (columns never affect each other), or None if over cap."""
    lane, t, events = Lane(i, name, start, seed), 0.0, []
    while lane.done_at is None:
        t += DT
        if t > cap:
            return None
        lane.step(t, events)
    return lane.done_at


def tune_start(i, name, seed, target, lo, hi):
    """Starting balls between lo and hi that make this column finish closest to `target` seconds.
    More balls = more hits = faster, so halve the range each try."""
    best = None
    for _ in range(9):
        start = (lo + hi) // 2
        t = lane_time(i, name, start, seed, target * 1.5)
        if t is not None and (best is None or abs(t - target) < abs(best[1] - target)):
            best = (start, t)
        if t is None or t > target:
            lo = start + 1                                        # too slow: more balls
        else:
            hi = start - 1
        if lo > hi:
            break
    return best


def similar_lanes(rng, seed):
    """4 rules from a similar start where 2 or 3 front-runners finish close. Returns ([(rule, start)], k) or None."""
    base = int(math.exp(rng.uniform(math.log(START_MIN), math.log(START_MAX))))
    timed = []
    for name, _, _ in RULES:                                     # all ~100: most explode or crawl
        t = lane_time(0, name, base, seed, MAX_LEN - 2)
        if t is not None and t >= MIN_LEN:
            timed.append((t, name))
    timed.sort()
    k = rng.choice([2, 3, 3])
    best = None
    for j in range(len(timed) - k + 1):                          # k front-runners in a row...
        lead = timed[j:j + k]
        spread = lead[-1][0] - lead[0][0]
        slow = [x for x in timed[j + k:] if x[0] >= lead[-1][0] + 1.0]   # ...and clearly slower ones after
        if spread <= CLOSE and len(slow) >= 4 - k and (best is None or spread < best[0]):
            best = (spread, lead, rng.sample(slow, 4 - k))
    if not best:
        return None
    _, lead, rest = best
    cols = list(range(4))
    rng.shuffle(cols)                                           # front-runners anywhere, not always 1 and 2
    target = sum(t for t, _ in lead) / k
    spec = [None] * 4
    lo, hi = int(base * (1 - JITTER)), max(int(base * (1 + JITTER)), int(base * (1 - JITTER)) + 1)
    for (t, name), col in zip(lead, cols):
        tuned = tune_start(col, name, seed, target, lo, hi)
        spec[col] = (name, tuned[0] if tuned else base)
    for (t, name), col in zip(rest, cols[k:]):
        spec[col] = (name, base)
    return spec, k


def progress(lane):
    """How far down a column is, in gates (e.g. 2.4 = past gate 2, 40% through gate 3)."""
    if lane.gate >= GATES:
        return float(GATES)
    return lane.gate + 1 - lane.hp[lane.gate] / GATE_HITS[lane.gate]


def score(race_spec, seed, k):
    """Simulate a race without drawing. Returns (score, info) or None if it's no good."""
    race = Race(race_spec, seed)
    leader, changes, step = None, 0, 0
    while not race.placed:
        race.step()
        step += 1
        if race.t > MAX_LEN:
            return None
        if step % 30 == 0 and race.winner is None:                # twice a second: who's in front?
            now = max(race.lanes, key=progress).i
            if leader is not None and now != leader:
                changes += 1
            leader = now
    order = race.order()
    length = order[-1].done_at
    if length < MIN_LEN:
        return None
    gap12 = order[1].done_at - order[0].done_at
    front = order[k - 1].done_at - order[0].done_at              # how tight the 2-3 front-runners are
    if gap12 > 1.0 or gap12 < 0.03:                              # close, but no dead heat (+0.00s looks odd)
        return None
    s = min(changes, 6) * 1.0 - gap12 * 4.0 - front * 1.5
    return s, {"length": round(length, 2), "gap12": round(gap12, 2), "front": round(front, 2),
               "close": k, "lead_changes": changes}


def find_race(rng, tries):
    best = None
    for _ in range(tries):
        seed = rng.randrange(10**9)
        found = similar_lanes(rng, seed)
        if not found:
            continue
        spec, k = found
        r = score(spec, seed, k)
        if r and (best is None or r[0] > best[0]):
            best = (r[0], spec, seed, r[1])
    return best


def metadata(spec, rng):
    names = [n for n, _ in spec]
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(a=names[0], b=names[1], c=names[2], d=names[3])
        if len(title) <= 90:                                        # YouTube max is 100; leave room for #shorts
            break
    lanes = "\n".join(f"{i + 1}. {n} (starts with {s:,} balls)" for i, (n, s) in enumerate(spec))
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(lanes=lanes), "tags": TAGS}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=3, help="videos to make (default 3)")
    ap.add_argument("--tries", type=int, default=12, help="random rule sets to try per video (default 12)")
    ap.add_argument("--seed", type=int, help="make the batch repeatable")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    os.makedirs(QUEUE, exist_ok=True)
    for n in range(args.count):
        found = find_race(rng, args.tries)
        if not found:
            print(f"video {n + 1}: no good race in {args.tries} tries, skipping")
            continue
        sc, spec, seed, info = found
        stem = os.path.join(QUEUE, datetime.now().strftime("short_%Y-%m-%d_%H%M%S") + f"_{n + 1}")
        race = Race(spec, seed)
        with open(stem + ".json", "w", encoding="utf-8") as f:
            json.dump(race.to_dict(), f, indent=2)
        print(f"video {n + 1}: {' / '.join(f'{a} ({b:,})' for a, b in spec)}  {info}")
        gate_video.render(stem + ".json")
        meta = metadata(spec, rng)
        meta["race"] = info
        with open(stem + ".meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        print(f"  title: {meta['title']}")


if __name__ == "__main__":
    main()
