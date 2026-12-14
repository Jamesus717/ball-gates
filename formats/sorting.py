"""Sorting race: which sort finishes first? (gate_sorting.py): see formats/__init__.py."""
import gate_sorting
from formats import Format

TITLES = [
    "Which sort finishes first? Pick 1, 2, 3 or 4",
    "{a} vs {b}: which sort wins?",
    "4 sorting algorithms race. Pick the winner!",
    "Sorting race: pick your algorithm",
    "Same balls, 4 sorts. Which one wins?",
]
DESCRIPTION = """4 sorting algorithms sort the same balls: {names}. Each gets the same number of steps per second. Start: {kind}.

Pick 1, 2, 3 or 4 before they start, then comment how you did!

#shorts #satisfying #sorting #algorithms #coding #maths #oddlysatisfying"""
TAGS = ["satisfying", "sorting", "sorting algorithms", "coding", "programming", "race", "oddly satisfying", "shorts"]


def metadata(knobs, rng):
    names = [gate_sorting.ALGOS[a][0].title() for a in knobs["algos"]]
    title = ""
    for t in rng.sample(TITLES, len(TITLES)):
        title = t.format(a=names[0], b=names[1])
        if len(title) <= 90:
            break
    kind = gate_sorting.KINDS[knobs["kind"]].lower()
    return {"title": f"{title} #shorts", "description": DESCRIPTION.format(names=", ".join(names), kind=kind),
            "tags": TAGS}


def make(ctx):
    """4 algorithms that make a close enough race, on a different kind of input from last time."""
    last = next((r.get("input") for r in reversed(ctx.history) if r.get("format") == "sorting"), None)
    found = gate_sorting.find_sorting(ctx.rng, last)
    if not found:
        print(f"video {ctx.n + 1}: no good sorting race found, skipping")
        return
    seed, knobs, info = found
    sim = gate_sorting.Sorting(seed, knobs, {"theme": ctx.theme, "format": "sorting"})
    ctx.emit("sorting", sim.to_dict(), metadata(knobs, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "sorting", "gates": [], "families": ["sorting"],
              "rules": ["sorting"], "theme": ctx.theme, "format": "sorting", "input": knobs["kind"]},
             [str(info)])


FORMAT = Format("sorting", "sorting_", slot=10, make=make)
