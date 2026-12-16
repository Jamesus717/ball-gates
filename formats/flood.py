"""Flood: will the water reach the bottom? (gate_flood.py): see formats/__init__.py."""
import gate_flood
from formats import Format

TITLES = [
    "Will the water reach the bottom?",
    "{open}% of the cells are open. Will the water get through?",
    "Yes or no: does the water make it to the bottom?",
    "Water vs {rows} rows of rocks: will it get through?",
    "Guess before it ends: will the water reach the bottom?",
]
DESCRIPTION = """Water pours in from the top and spreads through every open cell it can reach. {open}% of the cells are open, right at the tipping point where a path through shows up about half the time. Will it reach the bottom?

Comment YES or NO before the end!

#shorts #satisfying #maths #simulation #percolation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "maths", "water", "percolation", "oddly satisfying", "yes or no", "shorts"]


def metadata(info, rng):
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(open=round(info["open"]), rows=info["rows"])
        if len(title) <= 90:
            break
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(open=round(info["open"])), "tags": TAGS}


def make(ctx):
    """A late breakthrough or a near miss, about half and half."""
    found = gate_flood.find_flood(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good flood found, skipping")
        return
    seed, knobs, info = found
    sim = gate_flood.Flood(seed, knobs, {"theme": ctx.theme, "format": "flood"})
    ctx.emit("flood", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "flood", "gates": [], "families": ["flood"],
              "rules": ["flood"], "theme": ctx.theme, "format": "flood"},
             [str(info)])


FORMAT = Format("flood", "flood_", slot=8, make=make)
