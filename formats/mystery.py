"""Mystery drawing: what are the circles drawing? (gate_mystery.py): see formats/__init__.py."""
import gate_mystery
from formats import Format

TITLES = [
    "What are the circles drawing?",
    "Guess what the circles are drawing",
    "Only circles. Can you guess the picture?",
    "Guess the drawing before the last try",
    "How early can you guess this drawing?",
]
DESCRIPTION = """A chain of spinning circles draws a picture. First with 4 circles, then 12, then 90. Can you name it before the last try?

Comment your guess, and which try you got it on!

#shorts #satisfying #maths #fourier #drawing #guess #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "fourier", "epicycles", "drawing", "guess the drawing", "shorts"]


def metadata(rng):
    # never the shape's name: it is the answer
    return {"title": f"{rng.choice(TITLES)} #shorts", "description": DESCRIPTION, "tags": TAGS}


def make(ctx):
    """A shape not drawn in the last week, turned a little and maybe mirrored."""
    used = [r.get("shape") for r in ctx.history]
    seed, knobs, info = gate_mystery.find_mystery(ctx.rng, used)
    sim = gate_mystery.Mystery(seed, knobs, {"theme": ctx.theme, "format": "mystery"})
    ctx.emit("mystery", sim.to_dict(), metadata(ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "mystery", "gates": [], "families": ["mystery"],
              "rules": ["mystery"], "theme": ctx.theme, "format": "mystery", "shape": knobs["shape"]},
             [str(info)])


FORMAT = Format("mystery", "mystery_", slot=9, make=make)
