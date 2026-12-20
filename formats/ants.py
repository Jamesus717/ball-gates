"""Ant rules (Langton's ant): 1 ball, 2 rules, chaos, then a road out through the wall (gate_ants.py).
See formats/__init__.py."""
import gate_ants
from formats import Format

TITLES = [
    "1 ball, 2 rules. How many steps until it escapes?",
    "This ball follows 2 simple rules. Wait for step {h}",
    "2 rules, total chaos... then this happens",
    "Guess when the ball breaks out (2 rules only)",
    "It looks random for {h} steps. Then it builds a road",
]
DESCRIPTION = """One ball, two rules. On a blank cell it turns right, on a coloured cell it turns left. It flips the cell and steps forward. For thousands of steps it makes a messy blob, then out of nowhere it starts building a straight road and breaks through the wall.

How many steps did you guess? Comment before the end!

#shorts #satisfying #maths #langtonsant #simulation #emergence #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "langton's ant", "simulation", "emergence", "oddly satisfying", "shorts"]


def metadata(info, rng):
    h = f"{info['highway'] // 1000 * 1000:,}"
    return {"title": f"{rng.choice(TITLES).format(h=h)} #shorts", "description": DESCRIPTION, "tags": TAGS}


def make(ctx):
    """A start whose ball escapes in 5.5k to 17k steps, 24 to 30 s of video."""
    found = gate_ants.find_ants(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no ant start escaped in range, skipping")
        return
    seed, knobs, info = found
    sim = gate_ants.Ants(seed, knobs, {"theme": ctx.theme, "format": "ants"})
    ctx.emit("ants", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "ants", "gates": [], "families": ["ants"],
              "rules": ["ants"], "theme": ctx.theme, "format": "ants"},
             [str(info)])


FORMAT = Format("ants", "ants_", slot=17, make=make)
