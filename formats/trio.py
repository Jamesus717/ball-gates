"""1v1v1 maths race ("A vs B vs C", gate_trio.py): see formats/__init__.py."""
import gate_trio
from formats import Format
from gate_sim import Race

TAGS = ["ball race", "maths", "math", "satisfying", "simulation", "which wins", "shorts"]
TRIO_TITLES = [
    "{title}: who wins?",
    "{short}: who wins?",
    "3 rules, 1 winner: {short}",
    "{short}! Pick one before the drop",
]
TRIO_DESCRIPTION = """1v1v1 maths race: {title}. All three race down through 6 gates and every bounce knocks hits off the gate. When a gate breaks, the column's rule kicks in:
{left}: {left_rule}
{mid}: {mid_rule}
{right}: {right_rule}

Who did you pick? Comment before the end!

#shorts #maths #satisfying #simulation #ballrace"""
TRIO_TAGS = TAGS + ["1v1v1", "maths race", "factorial", "fibonacci", "exponential growth"]


def trio_metadata(duel, rng):
    title = ""
    for t in rng.sample(TRIO_TITLES, len(TRIO_TITLES)):
        title = t.format(title=duel["title"], short=duel["short"].title().replace(" Vs ", " vs "))
        if len(title) <= 90:
            break
    n, r = duel["names"], duel["rules"]
    desc = TRIO_DESCRIPTION.format(title=duel["title"], left=n[0], mid=n[1], right=n[2], left_rule=r[0],
                                   mid_rule=r[1], right_rule=r[2])
    return {"title": f"{title} #shorts", "description": desc, "tags": TRIO_TAGS}



def make(ctx):
    """A matchup not used this week if there is one, tuned close."""
    rng = ctx.rng
    recent = {tuple(r["rules"]) for r in ctx.history if r.get("format") == "trio"}
    fresh = [m for m in gate_trio.MATCHUPS if m not in recent] or gate_trio.MATCHUPS
    found = None
    for m in rng.sample(fresh, len(fresh)):
        found = gate_trio.find_trio(rng, tries=4, matchup=m)
        if found:
            break
    if not found:
        print(f"video {ctx.n + 1}: no close 1v1v1 found, skipping")
        return
    spec, seed, gates, trio, info = found
    race = Race(spec, seed, gates, "trio", {"theme": ctx.theme, "format": "trio", "duel": trio})
    ctx.emit("trio", race.to_dict(), trio_metadata(trio, rng), {"matchup": trio["title"], **info},
             ctx.record("trio", spec, gates),
             [f"{trio['title']}  {info}", "gate hits: " + ", ".join(f"{g['hits']:,}" for g in gates)])


FORMAT = Format("trio", "trio_", slot=4, make=make)
