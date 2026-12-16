"""Chaos fan: 100+ double pendulums, same start. When do they split? (gate_chaos.py): see formats/__init__.py."""
import gate_chaos
from formats import Format

TITLES = [
    "{n} pendulums, same start. When do they split?",
    "Guess the second these {n} pendulums split apart",
    "{n} pendulums swing as one... until they don't",
    "When does chaos win? Guess the second",
    "Less than a millionth of a degree apart. When do they split?",
]
DESCRIPTION = """{n} double pendulums let go from almost the same spot: less than a millionth of a degree apart. For a while they swing as one. Then chaos takes over and they burst into a rainbow fan.

Guess the second they split in the comments!

#shorts #satisfying #physics #chaos #simulation #doublependulum #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "chaos", "double pendulum", "butterfly effect", "oddly satisfying", "shorts"]


def metadata(info, rng):
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(n=info["pendulums"])
        if len(title) <= 90:
            break
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(n=info["pendulums"]), "tags": TAGS}


def make(ctx):
    """A start whose pendulums split 7 to 16 s in."""
    found = gate_chaos.find_chaos(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good chaos start found, skipping")
        return
    seed, knobs, info = found
    sim = gate_chaos.Chaos(seed, knobs, {"theme": ctx.theme, "format": "chaos"})
    ctx.emit("chaos", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "chaos", "gates": [], "families": ["chaos"],
              "rules": ["chaos"], "theme": ctx.theme, "format": "chaos"},
             [str(info)])


FORMAT = Format("chaos", "chaos_", slot=13, make=make)
