"""Make Shorts with no clicking: find exciting races, render them, write titles.

    python batch.py               # 3 videos into queue/
    python batch.py --count 5
    python batch.py --count 1 --scheme comeback --out C:\\temp\\test
    python batch.py --count 2 --format duel --out C:\\temp\\test     # 1v1 maths races (not in the daily run)
    python batch.py --theme light --out C:\\temp\\test

Each video gets a race scheme, spread so 3 videos get one of each:
    comeback   whoever leads halfway through the winner's race does not win
    steady     one column is never behind, from 2 s after the drop to the finish
    photo      1st and 2nd are 0.03 to 0.15 s apart

Every race gets its own gates (tough, weak, bouncy, rapid or narrow, gate_sim.py) and 4 rules from
4 different look-alike families (gate_rules.py).
A history file (posted/variety_history.json) keeps a week of races so the daily run stays fresh: no
gate layout and no scheme + families mix comes back within 7 days, rules used in the last 2 days sit
out, and videos from one day differ in their special gates and share at most 2 families. Every column starts with a similar number of balls
(within 10%). For each try it times a sample of rules from that start, picks 2 or 3 front-runners
that finish close together plus slower rules for the other columns, nudges the front-runners'
starting balls (still within 10%) to shape the race, and checks it against the scheme. Columns never
affect each other, so each is simulated on its own, without drawing (fast). The most exciting match is
rendered to MP4 with gate_video.py, with a .meta.json next to it holding the title, description and
tags. upload.py or buffer_post.py then posts everything in queue/.

The video opens with "pick 1, 2, 3 or 4" and a 3-2-1 countdown (gate_video.py).
No AI anywhere: titles come from the templates below.

Theme A/B test: themes.json picks the looks (gate_draw.THEMES). By default half the videos are dark,
half light: each takes whichever theme the last week's videos used less (a coin flip on a tie), so
it stays 50/50 across days, not just within a run. A trial in themes.json (e.g. sunset / neon /
candy for one week) replaces that with a fixed rotation over its dates, even across slots and
formats. The theme goes into the race JSON, the .meta.json ("race": {"theme": ...}), the history
and THEMES_LOG (posted/themes.csv: one line per video), so views can be compared later.

--format duel makes 1v1 maths races instead ("Factorial Ball vs 20 Fibonacci Balls", gate_duels.py),
with a spoken title card (gate_voice.py). --format trio makes 1v1v1 maths races ("Factorial Ball vs
2 Tripling Balls vs 30 Fibonacci Balls", gate_trio.py), also with a spoken title card. --format rings
makes "Escape the rings": a ball multiplies as it breaks rotating rings, and the video asks how many
balls there are at the end (gate_rings.py). Each format is one file in formats/ (see
formats/__init__.py). --daily N picks N different formats from there at random, avoiding yesterday's
(posted/daily_formats.json); the daily run is "batch.py --daily 3".
"""
import argparse
import itertools
import json
import math
import os
import random
from datetime import date, datetime, timedelta

import csv

import gate_video
from formats import REGISTRY
from gate_draw import THEMES as LOOKS
from gate_rules import FAMILIES, FAMILY_OF
from gate_sim import DT, Lane, Race, random_gates

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "queue")
HISTORY = os.path.join(HERE, "posted", "variety_history.json")
THEMES_LOG = os.path.join(HERE, "posted", "themes.csv")
THEMES_CONFIG = os.path.join(HERE, "themes.json")
DEFAULT_THEMES = ("dark", "light")
FORMATS = ("classic",) + tuple(REGISTRY)       # formats/*.py add the rest
DAILY_LOG = os.path.join(HERE, "posted", "daily_formats.json")   # which formats each day's run picked
KEEP_DAYS = 7                    # no repeat of a gate layout or scheme + families within this many days
REST_DAYS = 2                    # rules sit out this many days after being used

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
SAMPLE = 72                      # rules timed per try, spread over the families (~4-5 s a try)
TUNES = 12                       # starting counts tried when tuning a front-runner
VARIANTS = 6                     # best starting counts per front-runner that get mixed and matched
BUILDS = 3                       # sets of front-runners shaped per try, until one fits the scheme
SCHEMES = ("comeback", "steady", "photo")
DEAD_HEAT = 0.03                 # 1st and 2nd closer than this looks odd (+0.00s)
MAX_GAP = 1.0                    # seconds: 1st and 2nd further apart than this isn't exciting
PHOTO_GAP = 0.15                 # photo finish: 1st and 2nd no further apart than this
GRACE = 2.0                      # steady: the opening scramble before "never behind" counts
COMEBACK_LEAD = 0.05             # comeback: gates the halfway leader is ahead of the winner, so it shows
DESCRIPTION = """Four columns of balls race down through 6 gates. Every bounce knocks hits off the gate (some gates are tough, weak, bouncy, rapid or narrow). When a gate breaks, the column's maths rule changes how many balls it has.

{lanes}

Which number did you pick? Comment it before the end!

#shorts #maths #satisfying #simulation #ballrace"""
TAGS = ["ball race", "maths", "math", "satisfying", "simulation", "which wins", "shorts"]



def load_history(path, today):
    """The races of the last KEEP_DAYS days. A missing or broken file just means no history, and a
    broken entry is dropped on its own: it must never stop the daily run."""
    try:
        with open(path, encoding="utf-8") as f:
            races = list(json.load(f))
    except FileNotFoundError:
        return []
    except (OSError, ValueError, TypeError) as e:
        print(f"variety history unreadable, starting a new one: {e}")
        return []
    since = (today - timedelta(days=KEEP_DAYS)).isoformat()
    good = []
    for r in races:
        try:
            words = [r["date"], r["scheme"]]
            for key in ("gates", "families", "rules"):
                words += r[key] if isinstance(r[key], list) else [None]
            if not all(isinstance(w, str) for w in words):
                raise TypeError
            if r["date"] > since:
                good.append(r)
        except (KeyError, TypeError):
            print(f"variety history: skipping a broken entry: {str(r)[:80]}")
    return good


def save_history(path, races):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(races, f, indent=1)
    os.replace(path + ".tmp", path)


def record(day, scheme, spec, gates, theme=None, fmt="classic"):
    names = [n for n, _ in spec]
    return {"date": day.isoformat(), "scheme": scheme, "gates": [g["type"] for g in gates],
            "families": sorted(FAMILY_OF.get(n, "duel") for n in names), "rules": names,
            "theme": theme, "format": fmt}


def load_theme_plan(today, path=THEMES_CONFIG):
    """(themes, trial start) for today from themes.json: a trial's themes and its first day when
    one covers today, else the default themes and None. A missing or broken file, or unknown theme
    names, fall back to dark/light: it must never stop the daily run."""
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        return DEFAULT_THEMES, None
    except (OSError, ValueError) as e:
        print(f"themes.json unreadable, using dark/light: {e}")
        return DEFAULT_THEMES, None
    def known(names):
        return isinstance(names, list) and names and all(isinstance(n, str) and n in LOOKS for n in names)
    if not isinstance(cfg, dict):
        print("themes.json is not an object, using dark/light")
        return DEFAULT_THEMES, None
    trials = cfg.get("trials") or []
    for t in trials if isinstance(trials, list) else []:
        try:
            start, end = date.fromisoformat(t["from"]), date.fromisoformat(t["to"])
            if start <= today <= end:
                if known(t["themes"]):
                    return tuple(t["themes"]), start
                print(f"themes.json: trial {t.get('name')!r} names an unknown theme, skipping it")
        except (KeyError, TypeError, ValueError):
            print(f"themes.json: skipping a broken trial: {str(t)[:80]}")
    default = cfg.get("default")
    if default is not None and not known(default):
        print("themes.json: unknown default theme, using dark/light")
        default = None
    return tuple(default or DEFAULT_THEMES), None


def pick_theme(rng, history, themes=DEFAULT_THEMES):
    """The theme last week's videos used less; a coin flip on a tie. Entries with another theme don't count."""
    used = [r.get("theme") for r in history]
    counts = {t: used.count(t) for t in themes}
    least = [t for t in themes if counts[t] == min(counts.values())]
    return least[0] if len(least) == 1 else rng.choice(least)


def trial_theme(themes, start, today, position):
    """Fixed rotation for a trial: each day starts one theme further on, and the day's videos step
    through the list in order. With 3 themes and a day of 3 classic + 1 duel (positions 0-2, 3), every
    classic slot and the duel cycle all 3 themes every 3 days, so slots and formats stay even."""
    return themes[((today - start).days + position) % len(themes)]


def log_theme(path, stem, fmt, theme, scheme, title):
    """One line per video in the A/B log, to match up with views later (posts.csv has the same file name)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["made", "video", "format", "theme", "scheme", "title"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), os.path.basename(stem) + ".mp4", fmt, theme,
                    scheme, title])


def resting_rules(history, today):
    since = (today - timedelta(days=REST_DAYS)).isoformat()
    return {n for r in history if r["date"] > since for n in r["rules"]}


def fresh_gates(rng, history, today):
    """Random gates whose layout wasn't used this week and whose special types differ from today's others."""
    layouts = [r["gates"] for r in history]
    mixes = [set(r["gates"]) for r in history if r["date"] == today.isoformat()]
    for _ in range(200):
        gates = random_gates(rng)
        kinds = [g["type"] for g in gates]
        if kinds not in layouts and set(kinds) not in mixes:
            break
    return gates


def fresh_rules(spec, scheme, history, today):
    """True unless this scheme + families ran this week, or 3+ families match another video of today."""
    families = sorted(FAMILY_OF[n] for n, _ in spec)
    for r in history:
        if r["scheme"] == scheme and r["families"] == families:
            return False
        if r["date"] == today.isoformat() and len(set(families) & set(r["families"])) > 2:
            return False
    return True


def lane_run(i, name, start, seed, gates, cap=MAX_LEN):
    """One column on its own (columns never affect each other): its progress after every step until it
    finishes, or None if over cap. It finishes at len(trace) * DT, exactly as in a full Race."""
    lane, trace, events = Lane(i, name, start, seed, gates), [], []
    while lane.done_at is None:
        t = (len(trace) + 1) * DT
        if t > cap:
            return None
        lane.step(t, events)
        trace.append(lane.progress())
    return trace


def secs(trace):
    return len(trace) * DT


def tune_start(rng, i, name, seed, gates, aim, lo, hi, floor=0.0, close=0.3):
    """Try starting counts between lo and hi, looking for one that finishes close to `aim` seconds and not
    before `floor`. Returns every finish found as [(starting balls, trace)], best first. More balls usually means faster, so halve the range; many rules are jumpy, so after
    that try other starts until one lands within `close` seconds."""
    found, tried, a, b = [], set(), lo, hi
    spare = rng.sample(range(lo, hi + 1), min(TUNES, hi - lo + 1))
    while len(tried) < TUNES:
        if a <= b:
            start = (a + b) // 2
        else:
            start = next((x for x in spare if x not in tried), None)
            if start is None:
                break
        tried.add(start)
        trace = lane_run(i, name, start, seed, gates, min(MAX_LEN, aim * 1.5))
        if trace:
            rank = (secs(trace) < floor, abs(secs(trace) - aim))
            found.append((rank, start, trace))
            if not rank[0] and rank[1] <= close:
                break
        if a <= b:
            if trace is None or secs(trace) > aim:
                a = start + 1                                     # too slow: more balls
            else:
                b = start - 1
    return [x[1:] for x in sorted(found, key=lambda x: x[:2])]


def sample_rules(rng, resting=()):
    """SAMPLE rule names taken evenly from the families, so every try sees a different mix."""
    decks = [[r[0] for r in rules if r[0] not in resting] for rules in FAMILIES.values()]
    decks = [rng.sample(d, len(d)) for d in decks]
    rng.shuffle(decks)
    out = []
    while len(out) < SAMPLE and any(decks):
        out += [d.pop() for d in decks if d]
    return out[:SAMPLE]


def different(items, taken, count):
    """The first `count` (time, name, trace) items whose families differ from each other and from `taken`."""
    seen, out = {FAMILY_OF[x[1]] for x in taken}, []
    for x in items:
        if len(out) == count:
            break
        if FAMILY_OF[x[1]] not in seen:
            seen.add(FAMILY_OF[x[1]])
            out.append(x)
    return out


def never_behind(winner, other):
    """True if `other` is never ahead of `winner` after the opening scramble, until the winner finishes."""
    first = round(GRACE / DT)
    return all(other[min(s, len(other) - 1)] <= winner[s] for s in range(first, len(winner)))


def analyse(traces, k):
    """What kind of race these 4 columns make: (score per matching scheme, info), or None if it's no good."""
    if any(t is None for t in traces):
        return None
    order = sorted(range(4), key=lambda i: len(traces[i]))
    w = order[0]
    done = [secs(traces[i]) for i in order]
    gap12, length = done[1] - done[0], done[-1]
    if length < MIN_LEN or not DEAD_HEAT <= gap12 <= MAX_GAP:
        return None
    at = lambda i, s: traces[i][min(s, len(traces[i]) - 1)]
    leader, changes = None, 0
    for s in range(29, len(traces[w]) - 1, 30):                  # twice a second: who's in front?
        now = max(range(4), key=lambda i: at(i, s))
        if leader is not None and now != leader:
            changes += 1
        leader = now
    half = len(traces[w]) // 2 - 1                                # halfway through the winner's race
    ranked = sorted(range(4), key=lambda i: at(i, half), reverse=True)
    half_leader = ranked[0] if at(ranked[0], half) > at(ranked[1], half) else None
    deficit = at(half_leader, half) - at(w, half) if half_leader is not None else 0.0
    front = done[k - 1] - done[0]                                # how tight the 2-3 front-runners are
    base = min(changes, 6) * 1.0 - gap12 * 4.0 - front * 1.5
    schemes = {}
    if half_leader not in (None, w) and deficit >= COMEBACK_LEAD:
        schemes["comeback"] = base + min(deficit, 2.0) * 2.0
    if all(never_behind(traces[w], traces[i]) for i in order[1:]):
        schemes["steady"] = base
    if gap12 <= PHOTO_GAP:
        schemes["photo"] = base - gap12 * 10.0
    info = {"length": round(length, 2), "gap12": round(gap12, 3), "front": round(front, 2), "close": k,
            "lead_changes": changes, "winner": w + 1,
            "half_leader": None if half_leader is None else half_leader + 1}
    return schemes, base, info


def build_race(rng, seed, gates, scheme, base, window, slow, k):
    """Shape one set of front-runners into `scheme`.
    Returns the best race found as (score, spec, info, schemes it matches), or None."""
    early = lambda x: sum(x[2][:len(x[2]) // 2]) / (len(x[2]) // 2)
    if scheme == "steady":
        first = max(window, key=early)                          # a fast starter should win...
    elif scheme == "comeback":
        first = min(window, key=early)                          # ...or a late bloomer
    else:
        first = rng.choice(window)
    others = [x for x in window if x is not first]
    cols = list(range(4))
    rng.shuffle(cols)                                           # front-runners anywhere, not always 1 and 2
    target = sum(x[0] for x in window) / k
    lo, hi = int(base * (1 - JITTER)), max(int(base * (1 + JITTER)), int(base * (1 - JITTER)) + 1)
    tuned = tune_start(rng, cols[0], first[1], seed, gates, target, lo, hi, close=0.5)
    if not tuned:
        return None
    leads = [(cols[0], first[1], tuned)]                        # (column, rule, [(start, trace)])
    won = secs(tuned[0][1])
    photo = scheme == "photo"
    offsets = [0.08 if photo else rng.uniform(0.15, 0.5), rng.uniform(0.4, 1.4)]
    for n, (x, col, off) in enumerate(zip(others, cols[1:], offsets)):
        tuned = tune_start(rng, col, x[1], seed, gates, won + off, lo, hi, floor=won + DEAD_HEAT,
                           close=0.05 if photo and n == 0 else 0.3)
        if not tuned:
            return None
        leads.append((col, x[1], tuned))
    spec, traces = [None] * 4, [None] * 4
    pool = rng.sample(slow, len(slow))
    for col in cols[k:]:
        taken = [(0, name) for _, name, _ in leads] + [(0, s[0]) for s in spec if s]
        for x in different(pool, taken, 5):                     # this column's own timing differs from column 1's
            trace = lane_run(col, x[1], base, seed, gates)
            if trace and secs(trace) > won + 0.5 and (scheme != "steady" or never_behind(leads[0][2][0][1], trace)):
                spec[col], traces[col] = (x[1], base), trace
                pool.remove(x)
                break
        else:
            return None
    best, fallback = None, None                                  # mix and match the starts tried: free
    for combo in itertools.product(*(found[:VARIANTS] for _, _, found in leads)):
        for (col, name, _), (start, trace) in zip(leads, combo):
            spec[col], traces[col] = (name, start), trace
        r = analyse(traces, k)
        if not r:
            continue
        schemes, plain, info = r
        if scheme in schemes:
            if best is None or schemes[scheme] > best[0]:
                best = (schemes[scheme], list(spec), info, schemes)
        elif fallback is None or plain > fallback[0]:
            fallback = (plain, list(spec), info, schemes)
    return best or fallback


def try_race(rng, seed, gates, scheme, resting=()):
    """One try: 4 rules from 4 families, from a similar start, aimed at `scheme`.
    Returns (score, spec, info, schemes it matches) for the best build, or None."""
    base = int(math.exp(rng.uniform(math.log(START_MIN), math.log(START_MAX))))
    timed = []
    for name in sample_rules(rng, resting):                              # most explode or crawl
        trace = lane_run(0, name, base, seed, gates, MAX_LEN - 2)
        if trace and secs(trace) >= MIN_LEN:
            timed.append((secs(trace), name, trace))
    timed.sort(key=lambda x: x[0])
    k = rng.choice([2, 3, 3])
    windows = []
    for j in range(len(timed) - k + 1):                          # k front-runners close together...
        lead = different(timed[j:], [], k)
        if len(lead) < k or lead[-1][0] - lead[0][0] > CLOSE:
            continue
        slow = [x for x in timed if x[0] >= lead[-1][0] + 1.0    # ...and clearly slower ones after
                and FAMILY_OF[x[1]] not in {FAMILY_OF[y[1]] for y in lead}]
        if len(different(slow, [], 4 - k)) == 4 - k:
            windows.append((lead[-1][0] - lead[0][0], j, lead, slow))
    windows.sort(key=lambda x: x[:2])
    fallback = None
    tight = windows[:10]
    for _, _, lead, slow in rng.sample(tight, min(BUILDS, len(tight))):
        r = build_race(rng, seed, gates, scheme, base, lead, slow, k)
        if not r:
            continue
        if scheme in r[3]:
            return r
        if fallback is None or r[0] > fallback[0]:
            fallback = r
    return fallback


def find_race(rng, tries, scheme, history=(), today=None):
    """Best race for `scheme` over `tries` tries. With no match yet it keeps looking up to 3 times as long,
    then settles for the best other race, so a daily run doesn't come up short.
    Returns (spec, seed, gates, scheme the race really is, info) or None."""
    today = today or date.today()
    resting = resting_rules(history, today)
    best, other = None, None
    for n in range(tries * 3):
        if n >= tries and best:
            break
        seed = rng.randrange(10**9)
        gates = fresh_gates(rng, history, today)
        r = try_race(rng, seed, gates, scheme, resting)
        if not r:
            continue
        sc, spec, info, schemes = r
        label = scheme if scheme in schemes else next(iter(schemes), "open")
        if not fresh_rules(spec, label, history, today):
            continue
        if scheme in schemes:
            if best is None or sc > best[0]:
                best = (sc, spec, seed, gates, label, info)
        elif other is None or sc > other[0]:
            other = (sc, spec, seed, gates, label, info)
    found = best or other
    return found[1:] if found else None


def metadata(spec, rng):
    names = [n for n, _ in spec]
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(a=names[0], b=names[1], c=names[2], d=names[3])
        if len(title) <= 90:                                        # YouTube max is 100; leave room for #shorts
            break
    lanes = "\n".join(f"{i + 1}. {n} (starts with {s:,} balls)" for i, (n, s) in enumerate(spec))
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(lanes=lanes), "tags": TAGS}


class Ctx:
    """What a format's make() gets: the random generator, today's choices and emit() to finish a video."""

    def __init__(self, rng, args, n, theme, history, history_path, themes_path, today, fmt):
        self.rng, self.args, self.n, self.theme, self.today, self.fmt = rng, args, n, theme, today, fmt
        self.history, self.history_path, self.themes_path = history, history_path, themes_path

    def record(self, scheme, spec, gates):
        return record(self.today, scheme, spec, gates, self.theme, self.fmt)

    def emit(self, scheme, data, meta, race_info, hist, lines=()):
        """Write <fmt>_<stamp>_<n>.json, render it, write .meta.json, then the history and the themes log."""
        prefix = REGISTRY[self.fmt].prefix
        stem = os.path.join(self.args.out, datetime.now().strftime(prefix + "%Y-%m-%d_%H%M%S") + f"_{self.n + 1}")
        with open(stem + ".json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"video {self.n + 1} [{self.fmt}, {self.theme}]: " + (lines[0] if lines else ""))
        for ln in lines[1:]:
            print("  " + ln)
        gate_video.render(stem + ".json")
        meta["race"] = {"scheme": scheme, "theme": self.theme, "format": self.fmt, **race_info}
        with open(stem + ".meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        self.history.append(hist)
        save_history(self.history_path, self.history)
        log_theme(self.themes_path, stem, self.fmt, self.theme, scheme, meta["title"])
        print(f"  title: {meta['title']}")


def pick_daily(rng, k, today, path=None):
    """k different formats from the registry, avoiding the ones the previous run used where there is room."""
    path = path or DAILY_LOG
    pool = [n for n, f in REGISTRY.items() if f.daily]
    if k > len(pool):
        raise SystemExit(f"--daily {k}: only {len(pool)} formats registered ({', '.join(pool)})")
    log = {}
    try:
        with open(path, encoding="utf-8") as f:
            log = json.load(f)
    except (OSError, ValueError):
        pass
    before = [d for d in sorted(log) if d < today.isoformat()]
    last = set(log[before[-1]]) if before else set()
    fresh = [n for n in pool if n not in last]
    picks = rng.sample(fresh, min(k, len(fresh)))
    if len(picks) < k:                                  # not enough new ones: top up with yesterday's
        picks += rng.sample([n for n in pool if n in last], k - len(picks))
    log[today.isoformat()] = picks
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({d: log[d] for d in sorted(log)[-30:]}, f, indent=1)
    return picks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=3, help="videos to make (default 3)")
    ap.add_argument("--tries", type=int, default=12, help="random rule sets to try per video (default 12)")
    ap.add_argument("--seed", type=int, help="make the batch repeatable")
    ap.add_argument("--scheme", choices=SCHEMES, help="make every video this kind of race (default: spread them)")
    ap.add_argument("--out", default=QUEUE, help="folder for the videos (default queue/, which gets posted)")
    ap.add_argument("--theme", choices=sorted(LOOKS),
                    help="make every video this theme (default: themes.json: a trial's rotation, else half dark, half light)")
    ap.add_argument("--format", choices=FORMATS, default="classic",
                    help="classic = 4 columns (default); duel = 1v1 maths race; trio = 1v1v1 maths race; "
                         "rings = escape the rings (the daily run makes one duel, one trio, one rings)")
    ap.add_argument("--daily", type=int, metavar="N",
                    help="make N videos, each a DIFFERENT format picked at random from the formats/ registry "
                         "(not repeating yesterday's picks where possible); overrides --format and --count")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)
    today = date.today()
    in_queue = os.path.abspath(args.out) == os.path.abspath(QUEUE)
    history_path = HISTORY if in_queue else os.path.join(args.out, "variety_history.json")   # tests keep their own
    themes_path = THEMES_LOG if in_queue else os.path.join(args.out, "themes.csv")
    history = load_history(history_path, today)
    order = rng.sample(SCHEMES, len(SCHEMES))
    themes, trial_start = load_theme_plan(today)
    if args.daily:
        jobs = pick_daily(rng, args.daily, today, DAILY_LOG if in_queue else os.path.join(args.out, "daily_formats.json"))
        print("daily formats: " + ", ".join(jobs))
    else:
        jobs = [args.format] * args.count
    for n, fmt in enumerate(jobs):
        slot = REGISTRY[fmt].slot + (0 if args.daily else n) if fmt != "classic" else n
        if args.theme:
            theme = args.theme
        elif trial_start:                  # the day's slot order: classic videos 0, 1, 2 ..., then each format's own slot
            theme = trial_theme(themes, trial_start, today, slot)
        else:
            theme = pick_theme(rng, history, themes)
        if fmt != "classic":
            REGISTRY[fmt].make(Ctx(rng, args, n, theme, history, history_path, themes_path, today, fmt))
            continue
        want = args.scheme or order[n % len(order)]
        found = find_race(rng, args.tries, want, history, today)
        if not found:
            print(f"video {n + 1}: no good race in {args.tries * 3} tries, skipping")
            continue
        spec, seed, gates, scheme, info = found
        if scheme != want:
            print(f"video {n + 1}: no {want} race found, using a {scheme} one")
        stem = os.path.join(args.out, datetime.now().strftime("short_%Y-%m-%d_%H%M%S") + f"_{n + 1}")
        race = Race(spec, seed, gates, scheme, {"theme": theme, "format": "classic"})
        with open(stem + ".json", "w", encoding="utf-8") as f:
            json.dump(race.to_dict(), f, indent=2)
        print(f"video {n + 1} [{scheme}, {theme}]: {' / '.join(f'{a} ({b:,})' for a, b in spec)}  {info}")
        print("  gates: " + ", ".join(g["type"] for g in gates))
        gate_video.render(stem + ".json")
        meta = metadata(spec, rng)
        meta["race"] = {"scheme": scheme, "theme": theme, "format": "classic", **info}
        with open(stem + ".meta.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        history.append(record(today, scheme, spec, gates, theme))
        save_history(history_path, history)
        log_theme(themes_path, stem, "classic", theme, scheme, meta["title"])
        print(f"  title: {meta['title']}")


if __name__ == "__main__":
    main()
