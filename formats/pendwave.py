"""Pendulum wave: balls swing at slowly rising speeds, snake, scatter, then line up again (gate_pendwave.py).
See formats/__init__.py."""
import gate_pendwave
from formats import Format

TITLES = [
    "{n} balls, {n} speeds. Wait until they line up again",
    "Wait for it: {n} pendulums line up again after {t} seconds",
    "Watch these {n} balls turn into 2 lines, then 1",
    "{n} pendulums, each a bit faster. Do they ever line up?",
    "Chaos, snakes, then a perfect line: pendulum wave",
]
DESCRIPTION = """{n} balls swing side by side. Each one swings once more per {t} seconds than the one before, so they drift into snakes, spirals and chaos, then split into 4, 3 and 2 lines, and after exactly {t} seconds they are back in one perfect line.

Did you spot the 2 lines? Comment the moment you liked best!

#shorts #satisfying #physics #pendulum #pendulumwave #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "pendulum wave", "pendulum", "balls", "oddly satisfying", "shorts"]


def metadata(info, rng):
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(n=info["balls"], t=info["cycle"])
        if len(title) <= 90:
            break
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(n=info["balls"], t=info["cycle"]),
            "tags": TAGS}


def make(ctx):
    """14 to 22 balls, a 24 to 32 s cycle, rows or spokes."""
    seed, knobs, info = gate_pendwave.find_pendwave(ctx.rng)
    sim = gate_pendwave.PendWave(seed, knobs, {"theme": ctx.theme, "format": "pendwave"})
    ctx.emit("pendwave", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "pendwave", "gates": [], "families": ["pendwave"],
              "rules": ["pendwave"], "theme": ctx.theme, "format": "pendwave"},
             [str(info)])


FORMAT = Format("pendwave", "pendwave_", slot=14, make=make)
