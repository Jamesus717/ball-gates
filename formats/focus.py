"""Focus burst, ellipse vs stadium (gate_focus.py): see formats/__init__.py."""
import gate_focus
from formats import Format

TITLES = [
    "{n} balls explode. Will they ever meet again?",
    "Ellipse vs stadium: which brings the balls back together?",
    "Why do {n} balls keep meeting in an ellipse?",
    "{n} balls, one point, two shapes. Watch the ellipse",
    "The ellipse trick: every ball meets again",
]
DESCRIPTION = """{n} balls burst from one point at the same speed. In an ellipse, every path from one focus to the wall and on to the other focus is exactly the same length, so all the balls meet again at the same instant, {m} times in a row. Then the same burst in a stadium: they never come back together.

Did you know this one? Comment below!

#shorts #satisfying #maths #physics #ellipse #simulation #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "physics", "ellipse", "simulation", "oddly satisfying", "shorts"]


def metadata(info, rng):
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(n=info["balls"])
        if len(title) <= 90:
            break
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(n=info["balls"], m=info["meetings"]),
            "tags": TAGS}


def make(ctx):
    seed, knobs, info = gate_focus.find_focus(ctx.rng)
    sim = gate_focus.Focus(seed, knobs, {"theme": ctx.theme, "format": "focus"})
    ctx.emit("focus", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "focus", "gates": [], "families": ["focus"],
              "rules": ["focus"], "theme": ctx.theme, "format": "focus"},
             [str(info)])


FORMAT = Format("focus", "focus_", slot=7, make=make)
