"""Harmonograph: 2 pendulums steer 1 pen ball; count the loops (gate_harmono.py). See formats/__init__.py."""
import gate_harmono
from formats import Format

TITLES = [
    "2 pendulums, 1 pen. How many loops before it stops?",
    "Guess how many loops this pen draws",
    "2 pendulums draw this. Count the loops!",
    "Watch 2 pendulums draw with 1 ball. How many loops?",
    "How many loops until the pen stops?",
]
DESCRIPTION = """Two swinging pendulums steer one glowing pen ball. As they slow down, the line turns into lace and spirals into the middle. Ratio {ratio}{rot}.

How many loops will it draw? Guess in the comments before the end!

#shorts #satisfying #physics #harmonograph #pendulum #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "harmonograph", "pendulum", "drawing", "oddly satisfying", "shorts"]


def metadata(info, rng):
    rot = ", plus a rotary swing" if info["rotary"] else ""
    return {"title": f"{rng.choice(TITLES)} #shorts", "description": DESCRIPTION.format(ratio=info["ratio"], rot=rot),
            "tags": TAGS}


def make(ctx):
    """A drawing that fits the box and lasts 22 to 30 s."""
    found = gate_harmono.find_harmono(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no harmonograph fitted the box, skipping")
        return
    seed, knobs, info = found
    sim = gate_harmono.Harmono(seed, knobs, {"theme": ctx.theme, "format": "harmono"})
    ctx.emit("harmono", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "harmono", "gates": [], "families": ["harmono"],
              "rules": ["harmono"], "theme": ctx.theme, "format": "harmono"},
             [str(info)])


FORMAT = Format("harmono", "harmono_", slot=16, make=make)
