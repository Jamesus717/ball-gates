"""Galton board: which bin gets the most balls? (gate_galton.py): see formats/__init__.py."""
import gate_galton
from formats import Format

TITLES = [
    "Which bin wins? {n} balls, 9 bins",
    "{n} balls bounce down the pegs. Which bin gets the most?",
    "Pick a bin from 1 to 9 before the balls land",
    "Guess the winning bin: {n} balls, 12 rows of pegs",
    "Which bin fills up first? Pick 1 to 9",
]
DESCRIPTION = """{n} balls bounce down 12 rows of pegs into 9 bins. Every peg sends a ball left or right, and the balls pile up into a curve. Which bin ends with the most?

Pick 1 to 9 in the comments before the end!

#shorts #satisfying #maths #simulation #galtonboard #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "maths", "galton board", "bell curve", "oddly satisfying", "pick a number", "shorts"]


def metadata(info, rng):
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(n=info["balls"])
        if len(title) <= 90:
            break
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(n=info["balls"]), "tags": TAGS}


def make(ctx):
    """A board where the winning bin wins by 1 to 4 balls, with a late lead change."""
    found = gate_galton.find_galton(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no good Galton board found, skipping")
        return
    seed, knobs, info = found
    sim = gate_galton.Galton(seed, knobs, {"theme": ctx.theme, "format": "galton"})
    ctx.emit("galton", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "galton", "gates": [], "families": ["galton"],
              "rules": ["galton"], "theme": ctx.theme, "format": "galton"},
             [str(info)])


FORMAT = Format("galton", "galton_", slot=11, make=make)
