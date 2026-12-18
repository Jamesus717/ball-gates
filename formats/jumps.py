"""Random jumps (the chaos game): a ball hops to random corners and a fractal appears (gate_jumps.py).
See formats/__init__.py."""
import gate_jumps
from formats import Format

TITLES = [
    "A ball jumps to random corners. What shape appears?",
    "Pure randomness... then this shape appears",
    "{n} random jumps. Guess the shape before the end",
    "Random jumps make a perfect shape?! Guess it",
    "What shape do {n} random jumps draw?",
]
DESCRIPTION = """A ball jumps part of the way to a random corner, again and again, leaving a dot each time. The first jumps look like noise. Then {n} jumps later a sharp shape appears.

Guess the shape in the comments before the end!

#shorts #satisfying #maths #fractal #chaosgame #simulation #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "fractal", "chaos game", "random", "oddly satisfying", "shorts"]


def metadata(info, rng):
    # never the shape's name: it is the answer
    n = f"{info['dots'] // 1000 * 1000:,}"
    return {"title": f"{rng.choice(TITLES).format(n=n)} #shorts", "description": DESCRIPTION.format(n=n), "tags": TAGS}


def make(ctx):
    """A shape not used by this format in the last week (where there's one left)."""
    used = [r.get("jump_shape") for r in ctx.history if r.get("format") == "jumps"]
    seed, knobs, info = gate_jumps.find_jumps(ctx.rng, used)
    sim = gate_jumps.Jumps(seed, knobs, {"theme": ctx.theme, "format": "jumps"})
    ctx.emit("jumps", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "jumps", "gates": [], "families": ["jumps"],
              "rules": ["jumps"], "theme": ctx.theme, "format": "jumps", "jump_shape": knobs["shape"]},
             [str(info)])


FORMAT = Format("jumps", "jumps_", slot=15, make=make)
