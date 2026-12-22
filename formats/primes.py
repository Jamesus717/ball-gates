"""Prime spiral (Ulam): a ball walks a square spiral, only primes keep their ball; how many are left?
(gate_primes.py). See formats/__init__.py."""
import gate_primes
from formats import Format

TITLES = [
    "Only primes keep their ball. How many out of {n}?",
    "{n} numbers in a spiral. Guess how many are prime",
    "Why do the primes make lines?! Guess the count",
    "Only prime numbers stay. Watch the lines appear",
    "How many primes in {n} numbers? Guess before the end",
]
DESCRIPTION = """The numbers {a} to {b} spiral out from the middle. A ball walks the spiral and only the prime numbers keep their ball. Strange diagonal lines appear, and the longest one lights up at the end.

How many primes did you guess? Comment before the end!

#shorts #satisfying #maths #primes #ulamspiral #numbers #oddlysatisfying"""
TAGS = ["satisfying", "maths", "math", "prime numbers", "ulam spiral", "numbers", "oddly satisfying", "shorts"]


def metadata(info, rng):
    n = f"{info['numbers']:,}"
    a, b = info["start"], info["start"] + info["numbers"] - 1
    return {"title": f"{rng.choice(TITLES).format(n=n)} #shorts",
            "description": DESCRIPTION.format(a=f"{a:,}", b=f"{b:,}"), "tags": TAGS}


def make(ctx):
    """A spiral whose start number wasn't used by this format in the last week (where there's one left)."""
    used = [r.get("prime_start") for r in ctx.history if r.get("format") == "primes"]
    seed, knobs, info = gate_primes.find_primes(ctx.rng, used)
    sim = gate_primes.Primes(seed, knobs, {"theme": ctx.theme, "format": "primes"})
    ctx.emit("primes", sim.to_dict(), metadata(info, ctx.rng), info,
             {"date": ctx.today.isoformat(), "scheme": "primes", "gates": [], "families": ["primes"],
              "rules": ["primes"], "theme": ctx.theme, "format": "primes", "prime_start": knobs["start"]},
             [str(info)])


FORMAT = Format("primes", "primes_", slot=22, make=make)
