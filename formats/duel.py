"""1v1 maths race ("Factorial Ball vs 20 Fibonacci Balls", gate_duels.py): see formats/__init__.py."""
import gate_duels
from formats import Format
from gate_sim import Race

TAGS = ["ball race", "maths", "math", "satisfying", "simulation", "which wins", "shorts"]
DUEL_TITLES = [
    "{title}: who wins?",
    "{title}. Which one breaks every gate first?",
    "{title}! Pick one before the drop",
    "Can the {a} Ball beat {crowd} {b} Balls?",
]
DUEL_DESCRIPTION = """1v1 maths race: {title}. Both race down through 6 gates and every bounce knocks hits off the gate. When a gate breaks, the column's rule kicks in:
{left}: {left_rule}
{right}: {right_rule}

Who did you pick? Comment before the end!

#shorts #maths #satisfying #simulation #ballrace"""
DUEL_TAGS = TAGS + ["1v1", "maths race", "factorial", "fibonacci", "exponential growth"]


def duel_metadata(duel, rng):
    left, right = duel["names"]
    a = left.removesuffix(" Ball").removesuffix(" Balls")
    crowd, b = right.split(" ", 1)
    b = b.removesuffix(" Balls")
    title = ""
    for t in rng.sample(DUEL_TITLES, len(DUEL_TITLES)):
        title = t.format(title=duel["title"], a=a, b=b, crowd=crowd)
        if len(title) <= 90:
            break
    desc = DUEL_DESCRIPTION.format(title=duel["title"], left=left, right=right, left_rule=duel["rules"][0],
                                   right_rule=duel["rules"][1])
    return {"title": f"{title} #shorts", "description": desc, "tags": DUEL_TAGS}



def make(ctx):
    """A matchup not used this week if there is one, tuned close."""
    rng = ctx.rng
    recent = {tuple(r["rules"]) for r in ctx.history if r.get("format") == "duel"}
    fresh = [m for m in gate_duels.MATCHUPS if (m[1], m[4]) not in recent] or gate_duels.MATCHUPS
    found = None
    for m in rng.sample(fresh, len(fresh)):
        found = gate_duels.find_duel(rng, tries=4, matchup=m)
        if found:
            break
    if not found:
        print(f"video {ctx.n + 1}: no close 1v1 found, skipping")
        return
    spec, seed, gates, duel, info = found
    race = Race(spec, seed, gates, "duel", {"theme": ctx.theme, "format": "duel", "duel": duel})
    ctx.emit("duel", race.to_dict(), duel_metadata(duel, rng), {"matchup": duel["title"], **info},
             ctx.record("duel", spec, gates),
             [f"{duel['title']}  {info}", "gate hits: " + ", ".join(f"{g['hits']:,}" for g in gates)])


FORMAT = Format("duel", "duel_", slot=3, make=make)
