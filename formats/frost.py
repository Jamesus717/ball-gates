"""Frost race: a crystal grows ball by ball; which of 4 walls does it touch first? (gate_frost.py).
See formats/__init__.py."""
import gate_frost
from formats import Format

TITLES = [
    "Which wall does the frost touch first? Pick 1, 2, 3 or 4",
    "Pick a wall: 1, 2, 3 or 4. The frost decides",
    "{n} random balls grow a crystal. Which wall wins?",
    "Frost race: pick the wall it hits first",
    "Random balls stick together... which wall do they reach first?",
]
DESCRIPTION = """Balls wander in at random and stick wherever they touch the crystal, so it grows branching arms like frost on a window. The first arm to touch a wall wins.

Pick 1, 2, 3 or 4 in the comments before the end!

#shorts #satisfying #physics #crystal #frost #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "crystal", "frost", "dla", "pick a number", "oddly satisfying", "shorts"]


def metadata(info, rng):
    n = f"{info['balls'] // 100 * 100:,}"
    return {"title": f"{rng.choice(TITLES).format(n=n)} #shorts", "description": DESCRIPTION, "tags": TAGS}


def make(ctx):
    """A crystal with a near miss, 24 to 30 s."""
    seed, knobs, info = gate_frost.find_frost(ctx.rng)
    sim = gate_frost.Frost(seed, knobs, {"theme": ctx.theme, "format": "frost"})
    ctx.emit("frost", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "frost", "gates": [], "families": ["frost"],
              "rules": ["frost"], "theme": ctx.theme, "format": "frost"},
             [str(info)])


FORMAT = Format("frost", "frost_", slot=18, make=make)
