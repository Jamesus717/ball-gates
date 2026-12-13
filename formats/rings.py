"""Escape the rings (gate_rings.py): see formats/__init__.py."""
import gate_rings
from formats import Format

RINGS_TITLES = [
    "How many balls at the end? {n} rings, 1 ball",
    "1 ball, {n} rings: how many balls at the end?",
    "Escape the rings: guess the final ball count",
    "Every ring multiplies the balls. How many at the end?",
    "Break {n} rings: how many balls will there be?",
]
RINGS_DESCRIPTION = """One ball drops inside {n} rotating rings. Slip through a gap and the ring breaks and the balls multiply. Break the last ring: how many balls are there?

Guess the final count in the comments before the end!

#shorts #satisfying #simulation #physics #ballrace #oddlysatisfying"""
RINGS_TAGS = ["satisfying", "simulation", "physics", "balls", "rings", "oddly satisfying", "how many", "shorts"]

def rings_metadata(info, rng):
    title = ""
    for t in rng.sample(RINGS_TITLES, len(RINGS_TITLES)):
        title = t.format(n=info["rings"])
        if len(title) <= 90:
            break
    return {"title": f"{title} #shorts", "description": RINGS_DESCRIPTION.format(n=info["rings"]), "tags": RINGS_TAGS}



def make(ctx):
    """A layout whose race lasts 16 to 34 s."""
    found = gate_rings.find_rings(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good rings layout found, skipping")
        return
    seed, rings, info = found
    sim = gate_rings.Rings(seed, rings, {"theme": ctx.theme, "format": "rings"})
    ctx.emit("rings", sim.to_dict(), rings_metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "rings", "gates": [], "families": ["rings"],
               "rules": ["rings"], "theme": ctx.theme, "format": "rings"},
             [str(info)])


FORMAT = Format("rings", "rings_", slot=5, make=make)
