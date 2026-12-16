"""Ramp race: which ramp wins, then the magic bowl (gate_ramps.py): see formats/__init__.py."""
import gate_ramps
from formats import Format

TITLES = [
    "Which ramp wins? (Not the shortest one)",
    "4 ramps, same start, same finish. Which ball wins?",
    "Pick a ramp: the straight one never wins",
    "Which ball gets to the bottom first? Pick 1 to 4",
    "Same drop, 4 ramps: which one is fastest?",
]
DESCRIPTION = """4 balls roll with no friction down 4 ramps from the same start to the same finish. The shortest path is not the fastest. Then 5 balls let go at 5 heights in a magic bowl all reach the bottom at the same instant.

Pick 1, 2, 3 or 4 in the comments before the end!

#shorts #satisfying #physics #maths #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "maths", "ramp race", "cycloid", "oddly satisfying", "shorts"]


def metadata(info, rng):
    title = rng.choice(TITLES)
    return {"title": f"{title} #shorts", "description": DESCRIPTION, "tags": TAGS}


def make(ctx):
    """A close race (1st and 2nd 0.05 to 0.6 s apart) with a lead change, then the bowl."""
    found = gate_ramps.find_ramps(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good ramp race found, skipping")
        return
    seed, knobs, info = found
    sim = gate_ramps.Ramps(seed, knobs, {"theme": ctx.theme, "format": "ramps"})
    ctx.emit("ramps", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "ramps", "gates": [], "families": ["ramps"],
              "rules": ["ramps"], "theme": ctx.theme, "format": "ramps"},
             [str(info)])


FORMAT = Format("ramps", "ramps_", slot=12, make=make)
