"""Plinko race: 4 balls, one peg board, first past the line (gate_plinko.py): see formats/__init__.py."""
import gate_plinko
from formats import Format

TITLES = [
    "4 balls, one peg board. Which one wins?",
    "Pick 1, 2, 3 or 4: plinko race",
    "Plinko race: which ball is first to the bottom?",
    "Guess the winner before it lands: 4 balls, same pegs",
    "Same pegs, same drop, 4 balls. Who wins?",
]
DESCRIPTION = """4 identical balls drop through the same field of pegs. Every knock sends them somewhere new. The winner was only {margin} s clear of 2nd place this time. Which ball is first past the line?

Comment 1, 2, 3 or 4 before the end!

#shorts #satisfying #plinko #physics #simulation #oddlysatisfying"""
TAGS = ["satisfying", "simulation", "plinko", "physics", "ball race", "pick a number", "oddly satisfying", "shorts"]


def metadata(info, rng):
    return {"title": f"{rng.choice(TITLES)} #shorts", "description": DESCRIPTION.format(margin=info["margin"]), "tags": TAGS}


def make(ctx):
    found = gate_plinko.find_plinko(ctx.rng)
    if not found:
        print(f"video {ctx.n + 1}: no close plinko race found, skipping")
        return
    seed, knobs, info = found
    sim = gate_plinko.Plinko(seed, knobs, {"theme": ctx.theme, "format": "plinko"})
    ctx.emit("plinko", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "plinko", "gates": [], "families": ["plinko"],
              "rules": ["plinko"], "theme": ctx.theme, "format": "plinko"},
             [str(info)])


FORMAT = Format("plinko", "plinko_", slot=15, make=make)
