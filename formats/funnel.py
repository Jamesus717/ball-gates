"""Funnel race: 4 balls spiral down a funnel, first down the hole (gate_funnel.py): see formats/__init__.py."""
import gate_funnel
from formats import Format

TITLES = [
    "4 balls spiral down a funnel. Which drops first?",
    "Pick 1, 2, 3 or 4: funnel race",
    "Which ball falls down the hole first?",
    "Guess the winner: 4 balls, one funnel",
    "The slowest-looking ball wins? Funnel race",
]
DESCRIPTION = """4 identical balls start at the rim of a funnel with different amounts of spin. All of them spiral towards the hole. The winner was only {margin} s clear of 2nd place this time. Which ball drops first?

Comment 1, 2, 3 or 4 before the end!

#shorts #satisfying #funnel #physics #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "funnel", "physics", "ball race", "pick a number", "oddly satisfying", "shorts"]


def metadata(info, rng):
    return {"title": f"{rng.choice(TITLES)} #shorts", "description": DESCRIPTION.format(margin=info["margin"]), "tags": TAGS}


def make(ctx):
    found = gate_funnel.find_funnel(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no close funnel race found, skipping")
        return
    seed, knobs, info = found
    sim = gate_funnel.Funnel(seed, knobs, {"theme": ctx.theme, "format": "funnel"})
    ctx.emit("funnel", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "funnel", "gates": [], "families": ["funnel"],
              "rules": ["funnel"], "theme": ctx.theme, "format": "funnel"},
             [str(info)])


FORMAT = Format("funnel", "funnel_", slot=16, make=make)
