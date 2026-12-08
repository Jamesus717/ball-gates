"""Rules for gates.py. Each rule: (name, starting balls, f(n, k)).

n = balls now, k = the gate just broken (1 for the first gate).
Results are rounded down, never go below 1, and are capped so nothing explodes.
Rules that shrink start at 200 so they have somewhere to go.

Rules are grouped into FAMILIES of look-alikes ("Doubles", "x7" and "2n + 1" feel the same on screen).
batch.py never puts two rules from one family in the same race. A new rule goes in the family it looks like.
"""
import math
import random

S = 10      # default starting balls
BIG = 200   # start for shrinking rules

PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
FIB = [1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89]
CATALAN = [1, 1, 2, 5, 14, 42, 132, 429]


def next_prime(n):
    n += 1
    while n > 2 and any(n % p == 0 for p in range(2, math.isqrt(n) + 1)):
        n += 1
    return max(n, 2)


def totient(n):
    r, m, p = n, n, 2
    while p * p <= m:
        if m % p == 0:
            while m % p == 0:
                m //= p
            r -= r // p
        p += 1
    return r - r // m if m > 1 else r


def collatz(n, steps):
    for _ in range(steps):
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return n


def digit_sum(n):
    return sum(map(int, str(n)))


def digit_product(n):
    return math.prod(int(c) for c in str(n) if c != "0")


def divisors(n):
    out = set()
    for p in range(1, math.isqrt(n) + 1):
        if n % p == 0:
            out |= {p, n // p}
    return out


def biggest_prime(n):
    p, best = 2, 1
    while p * p <= n:
        while n % p == 0:
            n, best = n // p, p
        p += 1
    return max(best, n)


def next_fib(n):
    a, b = 1, 2
    while b <= n:
        a, b = b, a + b
    return b


def next_triangle(n):
    k = (math.isqrt(8 * n + 1) - 1) // 2 + 1
    return k * (k + 1) // 2


def next_power(n, base):
    v = 1
    while v <= n:
        v *= base
    return v


# look-alike family -> rules. One race never has two rules from the same family (batch.py).
FAMILIES = {
    "multiply": [  # xN and an+b: the count jumps by a steady factor
        ("Doubles", S, lambda n, k: n * 2),
        ("Triples", S, lambda n, k: n * 3),
        ("x4", S, lambda n, k: n * 4),
        ("x5", S, lambda n, k: n * 5),
        ("x6", S, lambda n, k: n * 6),
        ("x7", S, lambda n, k: n * 7),
        ("x8", S, lambda n, k: n * 8),
        ("x9", S, lambda n, k: n * 9),
        ("x10", S, lambda n, k: n * 10),
        ("x12 (a dozen)", S, lambda n, k: n * 12),
        ("2n + 1", S, lambda n, k: 2 * n + 1),
        ("2n - 3", S, lambda n, k: 2 * n - 3),
        ("3n - 1", S, lambda n, k: 3 * n - 1),
        ("3n + 1", S, lambda n, k: 3 * n + 1),
        ("5n - 20", S, lambda n, k: 5 * n - 20),
        ("x11", S, lambda n, k: n * 11),
        ("2n + 10", S, lambda n, k: 2 * n + 10),
        ("4n - 25", S, lambda n, k: 4 * n - 25),
    ],
    "percent": [  # decimal and percent changes
        ("x1.25", S, lambda n, k: n * 1.25),
        ("x1.5", S, lambda n, k: n * 1.5),
        ("Golden ratio (x1.618)", S, lambda n, k: round(n * 1.618)),
        ("+10%", S, lambda n, k: math.ceil(n * 1.1)),
        ("+50%", S, lambda n, k: math.ceil(n * 1.5)),
        ("x0.9", BIG, lambda n, k: n * 0.9),
        ("x0.75", BIG, lambda n, k: n * 0.75),
        ("-20%", BIG, lambda n, k: n * 0.8),
        ("+25%", S, lambda n, k: math.ceil(n * 1.25)),
        ("x2.5", S, lambda n, k: n * 2.5),
        ("x pi (3.14)", S, lambda n, k: n * math.pi),
        ("x e (2.718)", S, lambda n, k: n * math.e),
        ("-10%", BIG, lambda n, k: n * 0.9 - 1),
    ],
    "shrink": [  # fractions and take-aways
        ("Halves", BIG, lambda n, k: n // 2),
        ("Thirds", BIG, lambda n, k: n // 3),
        ("Quarters", BIG, lambda n, k: n // 4),
        ("Fifths", BIG, lambda n, k: n // 5),
        ("-10 each gate", BIG, lambda n, k: n - 10),
        ("-25 each gate", BIG, lambda n, k: n - 25),
        ("Lose 1/(k+1) of them", BIG, lambda n, k: n - n // (k + 1)),
        ("Average with 1000", BIG, lambda n, k: (n + 1000) // 2),
        ("Euler's totient", BIG, lambda n, k: totient(n)),
        ("Sixths", BIG, lambda n, k: n // 6),
        ("-50 each gate", BIG, lambda n, k: n - 50),
        ("Halve, then +30", BIG, lambda n, k: n // 2 + 30),
        ("Average with 5000", BIG, lambda n, k: (n + 5000) // 2),
    ],
    "add": [  # a fixed amount
        ("+5", S, lambda n, k: n + 5),
        ("+10", S, lambda n, k: n + 10),
        ("+25", S, lambda n, k: n + 25),
        ("+50", S, lambda n, k: n + 50),
        ("+100", S, lambda n, k: n + 100),
        ("+777", S, lambda n, k: n + 777),
        ("+33", S, lambda n, k: n + 33),
        ("+150", S, lambda n, k: n + 150),
        ("+250", S, lambda n, k: n + 250),
        ("+500", S, lambda n, k: n + 500),
        ("+1000", S, lambda n, k: n + 1000),
        ("+2,500", S, lambda n, k: n + 2500),
    ],
    "gate add": [  # adds more at each gate
        ("+10 x gate", S, lambda n, k: n + 10 * k),
        ("+ gate squared", S, lambda n, k: n + k * k),
        ("+ gate cubed", S, lambda n, k: n + k ** 3),
        ("+ triangle number", S, lambda n, k: n + k * (k + 1) // 2),
        ("+ 2^gate", S, lambda n, k: n + 2 ** k),
        ("+ 10^gate", S, lambda n, k: n + 10 ** k),
        ("+ gate!", S, lambda n, k: n + math.factorial(k)),
        ("+ prime x 10", S, lambda n, k: n + PRIMES[k - 1] * 10),
        ("+ Fibonacci x 10", S, lambda n, k: n + FIB[k] * 10),
        ("+100 x gate", S, lambda n, k: n + 100 * k),
        ("+ 3^gate", S, lambda n, k: n + 3 ** k),
        ("+ gate squared x 25", S, lambda n, k: n + 25 * k * k),
        ("+ 600 / gate", S, lambda n, k: n + 600 // k),
    ],
    "gate multiply": [  # multiplies by the gate number or a famous sequence
        ("Factorial (x2, x3, x4...)", S, lambda n, k: n * (k + 1)),
        ("x gate number", S, lambda n, k: n * k),
        ("x gate squared", S, lambda n, k: n * k * k),
        ("x 2^gate", S, lambda n, k: n * 2 ** k),
        ("x gate!", S, lambda n, k: n * math.factorial(k)),
        ("x prime (2, 3, 5, 7, 11)", S, lambda n, k: n * PRIMES[k - 1]),
        ("x Fibonacci (2, 3, 5, 8, 13)", S, lambda n, k: n * FIB[k + 2]),
        ("x Catalan (1, 2, 5, 14, 42)", S, lambda n, k: n * CATALAN[k]),
        ("x triangle number", S, lambda n, k: n * (k * (k + 1) // 2)),
        ("x (k+1)/k (harmonic)", S, lambda n, k: n * (k + 1) / k),
        ("2n + gate", S, lambda n, k: 2 * n + k),
        ("Power of gate (n^k)", S, lambda n, k: n ** k),
        ("x (gate + 2)", S, lambda n, k: n * (k + 2)),
        ("x odd (1, 3, 5, 7, 9)", S, lambda n, k: n * (2 * k - 1)),
    ],
    "self add": [  # adds something worked out from its own size
        ("+ own square root", S, lambda n, k: n + math.isqrt(n)),
        ("+ n / gate", S, lambda n, k: n + n // k),
        ("+ bits set x 20", S, lambda n, k: n + bin(n).count("1") * 20),
        ("+ log2 x 10", S, lambda n, k: n + int(math.log2(n)) * 10),
        ("x bit length", S, lambda n, k: n * n.bit_length()),
        ("+ cube root x 25", S, lambda n, k: n + round(n ** (1 / 3)) * 25),
        ("+ square root x 5", S, lambda n, k: n + math.isqrt(n) * 5),
        ("+ last two digits x 3", S, lambda n, k: n + (n % 100) * 3),
    ],
    "digits": [  # tricks with the written digits
        ("+ digit sum x 10", S, lambda n, k: n + digit_sum(n) * 10),
        ("Add its reverse", S, lambda n, k: n + int(str(n)[::-1])),
        ("Append gate number", S, lambda n, k: int(str(n) + str(k))),
        ("x number of digits", S, lambda n, k: n * len(str(n))),
        ("Copy the digits (12 -> 1212)", S, lambda n, k: int(str(n) * 2)),
        ("Drop last digit, +100", BIG, lambda n, k: n // 10 + 100),
        ("+ biggest digit x 40", S, lambda n, k: n + int(max(str(n))) * 40),
        ("+ digit product", S, lambda n, k: n + digit_product(n)),
        ("Digits, biggest first", S, lambda n, k: int("".join(sorted(str(n), reverse=True))) + 7),
        ("x digit sum", S, lambda n, k: n * digit_sum(n)),
        ("+ first digit x 100", S, lambda n, k: n + int(str(n)[0]) * 100),
        ("+ zeros x 300, +20", S, lambda n, k: n + str(n).count("0") * 300 + 20),
    ],
    "power": [  # squares and powers
        ("Squared", S, lambda n, k: n * n),
        ("Cubed", S, lambda n, k: n ** 3),
        ("n^1.5", S, lambda n, k: n ** 1.5),
        ("Squared, /10", 20, lambda n, k: n * n // 10),
        ("n² + 1", S, lambda n, k: n * n + 1),
        ("n² - n", S, lambda n, k: n * n - n),
        ("n^1.25", S, lambda n, k: n ** 1.25),
        ("n² / 50", 50, lambda n, k: n * n // 50),
        ("Add up 1 to n", S, lambda n, k: n * (n + 1) // 2),
        ("n^1.1, +50", S, lambda n, k: n ** 1.1 + 50),
    ],
    "root": [  # roots pull it back down
        ("Square root x 10", S, lambda n, k: math.isqrt(n) * 10),
        ("Cube root x 20", S, lambda n, k: round(n ** (1 / 3)) * 20),
        ("Square root x 25", S, lambda n, k: math.isqrt(n) * 25),
        ("Cube root x 100", S, lambda n, k: round(n ** (1 / 3)) * 100),
        ("Square root x gate x 10", S, lambda n, k: math.isqrt(n) * k * 10),
        ("Fourth root x 150", S, lambda n, k: round(n ** 0.25) * 150),
    ],
    "jump up": [  # jumps to the next special number
        ("Next square up", S, lambda n, k: (math.isqrt(n) + 1) ** 2),
        ("Next power of 2", S, lambda n, k: 1 << n.bit_length()),
        ("x7 mod 1000", S, lambda n, k: (n * 7) % 1000),
        ("Round up to next 100", S, lambda n, k: (n // 100 + 1) * 100),
        ("Next cube up", S, lambda n, k: (round(n ** (1 / 3)) + 1) ** 3),
        ("Next power of 3", S, lambda n, k: next_power(n, 3)),
        ("Next Fibonacci", S, lambda n, k: next_fib(n)),
        ("Next triangle number", S, lambda n, k: next_triangle(n)),
        ("Round up to next 250", S, lambda n, k: (n // 250 + 1) * 250),
    ],
    "primes": [  # primes and divisors
        ("Next prime after 2n", S, lambda n, k: next_prime(2 * n)),
        ("Next prime after n x gate", S, lambda n, k: next_prime(n * k)),
        ("Next prime", S, lambda n, k: next_prime(n)),
        ("+ divisors x 40", S, lambda n, k: n + len(divisors(n)) * 40),
        ("+ biggest prime factor", S, lambda n, k: n + biggest_prime(n)),
        ("Sum of its divisors", S, lambda n, k: sum(divisors(n))),
        ("+ totient", S, lambda n, k: n + totient(n)),
    ],
    "binary": [  # bit and remainder tricks
        ("n² mod 997", S, lambda n, k: (n * n) % 997),
        ("XOR 170", S, lambda n, k: n ^ 170),
        ("XOR 1000", S, lambda n, k: n ^ 1000),
        ("OR 255, +1", S, lambda n, k: (n | 255) + 1),
        ("x13 mod 5000", S, lambda n, k: (n * 13) % 5000),
        ("Flip the binary, +100", S, lambda n, k: int(bin(n)[:1:-1], 2) + 100),
        ("n² mod 5003", S, lambda n, k: (n * n) % 5003),
    ],
    "collatz": [  # halve if even, 3n+1 if odd
        ("Collatz, k steps", 27, lambda n, k: collatz(n, k)),
        ("Collatz, 10 steps", 27, lambda n, k: collatz(n, 10)),
        ("Collatz, 3 steps", 27, lambda n, k: collatz(n, 3)),
        ("Collatz, 3 steps, +200", S, lambda n, k: collatz(n, 3) + 200),
    ],
    "alternating": [  # one thing on odd gates, another on even
        ("x3 then /2", S, lambda n, k: n * 3 if k % 2 else n // 2),
        ("x10 then /2", S, lambda n, k: n * 10 if k % 2 else n // 2),
        ("+100 then halve", S, lambda n, k: n + 100 if k % 2 else n // 2),
        ("x3 then -10", S, lambda n, k: n * 3 if k % 2 else n - 10),
        ("Square then root", S, lambda n, k: n * n if k % 2 else math.isqrt(n)),
        ("x5 then -50", S, lambda n, k: n * 5 if k % 2 else n - 50),
        ("+500 then /2", S, lambda n, k: n + 500 if k % 2 else n // 2),
        ("x4 then /3", S, lambda n, k: n * 4 if k % 2 else n // 3),
        ("x2 then +300", S, lambda n, k: n * 2 if k % 2 else n + 300),
    ],
    "luck": [  # dice and coin flips
        ("Dice: x1 to x6", S, lambda n, k: n * random.randint(1, 6)),
        ("Coin flip: x2 or /2", S, lambda n, k: n * 2 if random.random() < 0.5 else n // 2),
        ("Random +0 to +100", S, lambda n, k: n + random.randint(0, 100)),
        ("Lucky 7: 1 in 3 for x7, else +1", S, lambda n, k: n * 7 if random.random() < 1 / 3 else n + 1),
        ("Jackpot: 1 in 10 for x100, else -10%", BIG, lambda n, k: n * 100 if random.random() < 0.1 else n * 0.9),
        ("Wild: x0.5 to x3", S, lambda n, k: n * random.uniform(0.5, 3)),
        ("Dice: +100 per pip", S, lambda n, k: n + 100 * random.randint(1, 6)),
        ("Coin flip: +400 or -20", S, lambda n, k: n + 400 if random.random() < 0.5 else n - 20),
        ("Roulette: 1 in 4 for x6, else +20", S, lambda n, k: n * 6 if random.random() < 0.25 else n + 20),
    ],
}

RULES = [r for rules in FAMILIES.values() for r in rules]
FAMILY_OF = {r[0]: family for family, rules in FAMILIES.items() for r in rules}

assert len(FAMILY_OF) == len(RULES), "rule names must be unique"

# ---- 1v1 maths races (gate_duels.py) --------------------------------------
# Kept out of FAMILIES so batch.py never puts them in a normal 4-column race.
# (name, starting balls, f(n, k), what it does at gate k, for the "x5 = 120" popups)
DUEL_RULES = [
    ("1v1 Factorial", 1, lambda n, k: n * (k + 1), lambda k: f"x{k + 1}"),
    ("1v1 Fibonacci", 1, lambda n, k: n * FIB[k + 1] // FIB[k], None),         # 1, 2, 3, 5, 8, 13 times the start
    ("1v1 Doubling", 1, lambda n, k: n * 2, lambda k: "x2"),
    ("1v1 Tripling", 1, lambda n, k: n * 3, lambda k: "x3"),
    ("1v1 Primes", 1, lambda n, k: n * PRIMES[k - 1], lambda k: f"x{PRIMES[k - 1]}"),
    ("1v1 +1", 1, lambda n, k: n + 1, lambda k: "+1"),
    ("1v1 +10", 1, lambda n, k: n + 10, lambda k: "+10"),
    ("1v1 +100", 1, lambda n, k: n + 100, lambda k: "+100"),
]
DUEL_OPS = {r[0]: r[3] for r in DUEL_RULES}
DUEL_RULES = [r[:3] for r in DUEL_RULES]
assert not {r[0] for r in DUEL_RULES} & set(FAMILY_OF), "1v1 rule names must differ from the normal ones"
