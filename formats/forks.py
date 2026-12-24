"""The road forks (bifurcation diagram): 1 path, 2, 4, 8, 16, chaos... then 3 (gate_forks.py).
See formats/__init__.py."""
import gate_forks
from formats import Format

TITLES = [
    "1, 2, 4, 8, 16... what comes next?",
    "1 ball keeps splitting. What comes after 16?",
    "The road keeps forking. Wait for the end",
    "One tiny formula. Watch it break",
    "Listen to order turn into chaos",
]
DESCRIPTION = """One tiny formula decides where the ball lands next. Turn one dial up slowly and 1 path becomes 2, then 4, 8, 16... and then something strange happens. Every landing plays a note, so you can hear it too.

What did you think came after 16? Comment below!

#shorts #satisfying #maths #chaos #simulation #pattern #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "chaos theory", "bifurcation", "simulation", "oddly satisfying", "shorts"]


def metadata(info, rng):
    return {"title": f"{rng.choice(TITLES)} #shorts", "description": DESCRIPTION, "tags": TAGS}


def make(ctx):
    """A formula + way up that this format didn't use in the last week (where there's one left)."""
    used = [tuple(r.get("fork_look") or ()) for r in ctx.history if r.get("format") == "forks"]
    seed, knobs, info = gate_forks.find_forks(ctx.rng, used)
    sim = gate_forks.Forks(seed, knobs, {"theme": ctx.theme, "format": "forks"})
    ctx.emit("forks", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "forks", "gates": [], "families": ["forks"],
              "rules": ["forks"], "theme": ctx.theme, "format": "forks", "fork_look": [knobs["map"], knobs["flip"]]},
             [str(info)])


FORMAT = Format("forks", "forks_", slot=24, make=make)
