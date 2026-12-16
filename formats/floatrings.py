"""Zero / low gravity rings (gate_rings.FloatRings): see formats/__init__.py."""
import gate_rings
from formats import Format

TITLES = [
    "Zero gravity: how many balls at the end?",
    "{n} rings, no gravity: how many balls at the end?",
    "No gravity, 1 ball, {n} rings. Guess the final count",
    "What happens to {n} rings with no gravity?",
    "Gravity switches back on at the end. How many balls?",
]
DESCRIPTION = """One ball floats inside {n} rotating rings with {what}. It ricochets round until it slips through a gap: the ring breaks and the balls multiply. When the last ring breaks, gravity switches back on. How many balls are there?

Guess the final count in the comments before the end!

#shorts #satisfying #simulation #physics #zerogravity #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "physics", "zero gravity", "balls", "rings", "oddly satisfying", "shorts"]


def metadata(info, rng):
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(n=info["rings"])
        if len(title) <= 90:
            break
    what = "zero gravity" if info["gravity"] == 0 else f"{info['gravity']}% of normal gravity"
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(n=info["rings"], what=what), "tags": TAGS}


def make(ctx):
    """A layout whose race lasts 16 to 34 s, at zero or low gravity."""
    share = ctx.rng.choice(gate_rings.FLOAT_GRAVITY)
    extra = {"gravity": round(share * gate_rings.GRAVITY, 1)}
    found = gate_rings.find_rings(ctx.rng, cls=gate_rings.FloatRings, extra=extra)
    if not found:
        print(f"video {ctx.n + 1}: no good zero-gravity rings layout found, skipping")
        return
    seed, rings, info = found
    info["gravity"] = round(share * 100)
    sim = gate_rings.FloatRings(seed, rings, {"theme": ctx.theme, "format": "floatrings", **extra})
    ctx.emit("floatrings", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "floatrings", "gates": [], "families": ["floatrings"],
              "rules": ["floatrings"], "theme": ctx.theme, "format": "floatrings"},
             [str(info)])


FORMAT = Format("floatrings", "floatrings_", slot=6, make=make)
