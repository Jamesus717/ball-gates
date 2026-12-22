"""Collatz coral: 4 numbered balls hop down a coral to 1; which number takes the most steps?
(gate_collatz.py). See formats/__init__.py."""
import gate_collatz
from formats import Format

TITLES = [
    "Which number takes the longest to reach 1?",
    "{a}, {b}, {c} or {d}: which takes the most steps?",
    "Halve it or triple it +1. Which number lasts longest?",
    "The simplest unsolved maths problem, as a race",
    "Pick a number: which one takes longest to fall to 1?",
]
DESCRIPTION = """Four numbers follow one rule: if it's even, halve it; if it's odd, times 3 plus 1. Every number seems to end at 1, but nobody has ever proved it. Each number has its own spot on the coral, and its ball hops down one step at a time.

{a}, {b}, {c} or {d}: which takes the most steps? Comment before the end!

#shorts #satisfying #maths #collatz #simulation #numbers #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "collatz", "3n+1", "numbers", "oddly satisfying", "shorts"]


def metadata(info, rng):
    a, b, c, d = info["nums"]
    return {"title": f"{rng.choice(TITLES).format(a=a, b=b, c=c, d=d)} #shorts",
            "description": DESCRIPTION.format(a=a, b=b, c=c, d=d), "tags": TAGS}


def make(ctx):
    """4 numbers whose longest is 60-140 steps and 1-5 steps ahead of the next, about 23-29 s."""
    seed, knobs, info = gate_collatz.find_collatz(ctx.rng)
    sim = gate_collatz.Collatz(seed, knobs, {"theme": ctx.theme, "format": "collatz"})
    ctx.emit("collatz", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "collatz", "gates": [], "families": ["collatz"],
              "rules": ["collatz"], "theme": ctx.theme, "format": "collatz"},
             [str(info)])


FORMAT = Format("collatz", "collatz_", slot=21, make=make)
