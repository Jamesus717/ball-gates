"""Lava floor: 10 balls, the floor tiles drop one by one. Last ball standing (gate_lava.py): see formats/__init__.py."""
import gate_lava
from formats import Format

TITLES = [
    "10 balls, the floor is turning to lava. Who survives?",
    "Last ball standing: pick your number",
    "The floor drops tile by tile. Which ball is left?",
    "Pick a ball: only one survives the lava floor",
    "10 balls, 12 tiles, one survivor. Guess before the end!",
]
DESCRIPTION = """{n} identical balls bounce on a floor of {tiles} tiles. One by one a tile flashes and drops into the lava, and every ball over the gap falls in. Same balls, same start energy, only luck decides. Which number is the last one standing?

Comment your pick before the end!

#shorts #satisfying #physics #lava #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "lava", "last one standing", "pick a number", "oddly satisfying", "shorts"]


def metadata(info, rng):
    return {"title": f"{rng.choice(TITLES)} #shorts", "description": DESCRIPTION.format(n=info["balls"], tiles=info["tiles"]),
            "tags": TAGS}


def make(ctx):
    found = gate_lava.find_lava(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good lava run found, skipping")
        return
    seed, knobs, info = found
    sim = gate_lava.Lava(seed, knobs, {"theme": ctx.theme, "format": "lava"})
    ctx.emit("lava", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "lava", "gates": [], "families": ["lava"],
              "rules": ["lava"], "theme": ctx.theme, "format": "lava"},
             [str(info)])


FORMAT = Format("lava", "lava_", slot=14, make=make)
