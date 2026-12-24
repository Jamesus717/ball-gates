"""Butterfly chaos (Lorenz): hundreds of balls start as one dot; which wing holds more at the end?
(gate_butterfly.py). See formats/__init__.py."""
import gate_butterfly
from formats import Format

TITLES = [
    "{n} balls in 1 dot. Left or right wing?",
    "Left or right? {n} balls, 1 butterfly",
    "{n} balls start together. Which wing wins?",
    "Same start, same rules... then chaos. Pick a wing",
    "Pick a side before the {n} balls split",
]
DESCRIPTION = """{n} balls start in the same dot, a hair apart, and all follow the same three equations (the Lorenz butterfly). At first they fly as one. Then chaos tears them apart over two wings. Which wing holds more balls when time is up?

Left or right? Comment before the end!

#shorts #satisfying #maths #chaos #butterflyeffect #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "maths", "chaos", "butterfly effect", "lorenz attractor", "oddly satisfying", "shorts"]


def metadata(info, rng):
    n = info["balls"]
    return {"title": f"{rng.choice(TITLES).format(n=n)} #shorts", "description": DESCRIPTION.format(n=n), "tags": TAGS}


def make(ctx):
    """A start that splits 7 to 14 s in and ends close."""
    found = gate_butterfly.find_butterfly(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good butterfly start found, skipping")
        return
    seed, knobs, info = found
    sim = gate_butterfly.Butterfly(seed, knobs, {"theme": ctx.theme, "format": "butterfly"})
    ctx.emit("butterfly", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "butterfly", "gates": [], "families": ["butterfly"],
              "rules": ["butterfly"], "theme": ctx.theme, "format": "butterfly"},
             [str(info)])


FORMAT = Format("butterfly", "butterfly_", slot=23, make=make)
