"""Shark vs swarm: 1 shark ball hunts a flock of boids for 30 s; how many survive? (gate_shark.py).
See formats/__init__.py."""
import gate_shark
from formats import Format

TITLES = [
    "1 shark, {n} balls, 30 seconds. How many survive?",
    "Can 1 shark eat all {n} balls in 30 seconds?",
    "Guess how many balls survive the shark",
    "{n} balls vs 1 shark: guess the survivors",
    "The swarm vs the shark. Who wins in 30 seconds?",
]
DESCRIPTION = """{n} small balls swim as a swarm: they keep apart, follow their neighbours and flee together. One shark ball hunts them for 30 seconds and gets faster with every catch.

How many survive? Comment your guess before the end!

#shorts #satisfying #simulation #boids #swarm #shark #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "boids", "swarm", "shark", "balls", "oddly satisfying", "shorts"]


def metadata(info, rng):
    n = info["balls"]
    return {"title": f"{rng.choice(TITLES).format(n=n)} #shorts", "description": DESCRIPTION.format(n=n), "tags": TAGS}


def make(ctx):
    """Half the time a few survive, half the time a late clean sweep."""
    seed, knobs, info = gate_shark.find_shark(ctx.rng)
    sim = gate_shark.Shark(seed, knobs, {"theme": ctx.theme, "format": "shark"})
    ctx.emit("shark", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "shark", "gates": [], "families": ["shark"],
              "rules": ["shark"], "theme": ctx.theme, "format": "shark"},
             [str(info)])


FORMAT = Format("shark", "shark_", slot=19, make=make)
