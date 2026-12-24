"""Fireflies (coupled clocks): 100+ balls blink at random; when do they all blink together?
(gate_fireflies.py). See formats/__init__.py."""
import gate_fireflies
from formats import Format

TITLES = [
    "{n} balls blink at random. When do they sync?",
    "Guess the second all {n} balls blink together",
    "Nobody is in charge. Watch {n} balls find one beat",
    "Wait until all {n} blink at once",
    "From a mess to one beat: guess the second",
]
DESCRIPTION = """{n} balls blink at random. Each one only copies its neighbours a little, like real fireflies do. Patches agree, waves roll across, and then the whole crowd blinks as one.

Guess the second they all blink together in the comments!

#shorts #satisfying #fireflies #simulation #science #sync #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "fireflies", "synchronization", "science", "pattern", "oddly satisfying", "shorts"]


def metadata(info, rng):
    n = info["balls"]
    return {"title": f"{rng.choice(TITLES).format(n=n)} #shorts", "description": DESCRIPTION.format(n=n), "tags": TAGS}


def make(ctx):
    """A start that falls into step 12 to 22 s in, in a layout not used in the last week (where possible)."""
    used = [r.get("firefly_layout") for r in ctx.history if r.get("format") == "fireflies"]
    found = gate_fireflies.find_fireflies(ctx.rng, used)
    if not found:
        print(f"video {ctx.n + 1}: no good fireflies start found, skipping")
        return
    seed, knobs, info = found
    sim = gate_fireflies.Fireflies(seed, knobs, {"theme": ctx.theme, "format": "fireflies"})
    ctx.emit("fireflies", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "fireflies", "gates": [], "families": ["fireflies"],
              "rules": ["fireflies"], "theme": ctx.theme, "format": "fireflies", "firefly_layout": knobs["layout"]},
             [str(info)])


FORMAT = Format("fireflies", "fireflies_", slot=25, make=make)
