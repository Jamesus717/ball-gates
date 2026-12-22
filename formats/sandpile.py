"""Sand pile (the abelian sandpile): sand pours on 1 to 3 spots; how many grains until it touches the edge?
(gate_sandpile.py). See formats/__init__.py."""
import gate_sandpile
from formats import Format

TITLES = [
    "How many grains until the sand touches the edge?",
    "Sand pours on {where}. Guess the grain count",
    "4 grains = it spills. How many until the edge?",
    "This sand pile makes a perfect pattern. How many grains?",
    "Guess when the sand hits the wall",
]
DESCRIPTION = """Sand pours onto {where}. Any cell with 4 grains spills one grain to each side, which can make its neighbours spill too: avalanches. The pile grows into a sharp, symmetric pattern until the first grain reaches the edge.

How many grains did you guess? Comment before the end!

#shorts #satisfying #maths #sandpile #simulation #fractal #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "sandpile", "simulation", "fractal", "oddly satisfying", "shorts"]


def metadata(info, rng):
    where = "one spot" if info["spots"] == 1 else f"{info['spots']} spots"
    return {"title": f"{rng.choice(TITLES).format(where=where)} #shorts", "description": DESCRIPTION.format(where=where),
            "tags": TAGS}


def make(ctx):
    """A pour that touches the edge after 6k to 30k grains, 22 to 28 s."""
    found = gate_sandpile.find_sandpile(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no sand pile in range, skipping")
        return
    seed, knobs, info = found
    sim = gate_sandpile.Sandpile(seed, knobs, {"theme": ctx.theme, "format": "sandpile"})
    ctx.emit("sandpile", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "sandpile", "gates": [], "families": ["sandpile"],
              "rules": ["sandpile"], "theme": ctx.theme, "format": "sandpile"},
             [str(info)])


FORMAT = Format("sandpile", "sandpile_", slot=20, make=make)
