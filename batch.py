"""Make Shorts with no clicking: find exciting races, render them, write titles.

    python batch.py               # 3 videos into queue/
    python batch.py --count 5

For each video it tries random sets of 4 rules, tunes each column's starting
balls so all four finish near the same moment (a photo finish), simulates them
without drawing (fast), keeps the most exciting one,
renders it to MP4 with gate_video.py and writes a .meta.json next to it with
the title, description and tags. upload.py then posts everything in queue/.

"Exciting" = close finish + the lead changing hands + a good length.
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
    "{a} vs {b} vs {c} vs {d}: which rule wins?",
    "Which maths rule wins? {a} vs {b} vs {c} vs {d}",
    "4 maths rules race to the bottom. Who wins?",
    "Guess the winner: {a}, {b}, {c} or {d}?",
    "Which rule breaks every gate first?",
]
DESCRIPTION = """Four columns of balls race down through 6 gates. Every bounce knocks hits off the gate. When a gate breaks, the column's maths rule changes how many balls it has.

{lanes}

Which one did you pick? Comment your guess before the end!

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


def tune_start(i, name, seed, target):
    """Starting balls that make this column finish as close to `target` seconds as we can find.
    More balls = more hits = faster, so halve the range each try (on a log scale, 1 to 10 million)."""
    lo, hi, best = 0.0, math.log(10**7), None
    for _ in range(16):
        mid = (lo + hi) / 2
        start = max(1, int(math.exp(mid)))
        t = lane_time(i, name, start, seed, target * 1.5)
        if t is not None and (best is None or abs(t - target) < abs(best[1] - target)):
            best = (start, t)
        if t is None or t > target:
            lo = mid                                              # too slow: more balls
        else:
            hi = mid
    return best


def tuned_lanes(rng, seed):
    """4 random rules with starting balls tuned so they all finish near the same moment, or None."""
    target = rng.uniform(MIN_LEN + 7, MAX_LEN - 12)
    lanes = []
    for name, _, _ in rng.sample(RULES, 16):                       # up to 16 rules to find 4 that fit
        best = tune_start(len(lanes), name, seed, target)
        if best and abs(best[1] - target) <= 0.6:                  # can't hit the time (e.g. pure luck): skip it
            lanes.append((name, best[0]))
            if len(lanes) == 4:
                return lanes
    return None


def progress(lane):
    """How far down a column is, in gates (e.g. 2.4 = past gate 2, 40% through gate 3)."""
    if lane.gate >= GATES:
        return float(GATES)
    return lane.gate + 1 - lane.hp[lane.gate] / GATE_HITS[lane.gate]


def score(race_spec, seed):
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
    spread = order[-1].done_at - order[0].done_at
    s = min(changes, 6) * 1.0 - gap12 * 3.0 - spread * 0.5
    return s, {"length": round(length, 2), "gap12": round(gap12, 2), "spread": round(spread, 2),
               "lead_changes": changes}


def find_race(rng, tries):
    best = None
    for _ in range(tries):
        seed = rng.randrange(10**9)
        spec = tuned_lanes(rng, seed)
        if not spec:
            continue
        r = score(spec, seed)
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
