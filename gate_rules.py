"""Rules for gates.py. Each rule: (name, starting balls, f(n, k)).

n = balls now, k = the gate just broken (1 for the first gate).
Results are rounded down, never go below 1, and are capped so nothing explodes.
Rules that shrink start at 200 so they have somewhere to go.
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


RULES = [
    # --- multiply ---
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
    ("x1.25", S, lambda n, k: n * 1.25),
    ("x1.5", S, lambda n, k: n * 1.5),
    ("Golden ratio (x1.618)", S, lambda n, k: round(n * 1.618)),
    # --- divide / shrink ---
    ("Halves", BIG, lambda n, k: n // 2),
    ("Thirds", BIG, lambda n, k: n // 3),
    ("Quarters", BIG, lambda n, k: n // 4),
    ("Fifths", BIG, lambda n, k: n // 5),
    ("x0.9", BIG, lambda n, k: n * 0.9),
    ("x0.75", BIG, lambda n, k: n * 0.75),
    ("-20%", BIG, lambda n, k: n * 0.8),
    ("-10 each gate", BIG, lambda n, k: n - 10),
    ("-25 each gate", BIG, lambda n, k: n - 25),
    ("Lose 1/(k+1) of them", BIG, lambda n, k: n - n // (k + 1)),
    ("Drop last digit, +100", BIG, lambda n, k: n // 10 + 100),
    ("Average with 1000", BIG, lambda n, k: (n + 1000) // 2),
    ("Euler's totient", BIG, lambda n, k: totient(n)),
    # --- add ---
    ("+5", S, lambda n, k: n + 5),
    ("+10", S, lambda n, k: n + 10),
    ("+25", S, lambda n, k: n + 25),
    ("+50", S, lambda n, k: n + 50),
    ("+100", S, lambda n, k: n + 100),
    ("+777", S, lambda n, k: n + 777),
    ("+10%", S, lambda n, k: math.ceil(n * 1.1)),
    ("+50%", S, lambda n, k: math.ceil(n * 1.5)),
    ("+10 x gate", S, lambda n, k: n + 10 * k),
    ("+ gate squared", S, lambda n, k: n + k * k),
    ("+ gate cubed", S, lambda n, k: n + k ** 3),
    ("+ triangle number", S, lambda n, k: n + k * (k + 1) // 2),
    ("+ 2^gate", S, lambda n, k: n + 2 ** k),
    ("+ 10^gate", S, lambda n, k: n + 10 ** k),
    ("+ gate!", S, lambda n, k: n + math.factorial(k)),
    ("+ prime x 10", S, lambda n, k: n + PRIMES[k - 1] * 10),
    ("+ Fibonacci x 10", S, lambda n, k: n + FIB[k] * 10),
    ("+ own square root", S, lambda n, k: n + math.isqrt(n)),
    ("+ n / gate", S, lambda n, k: n + n // k),
    ("+ digit sum x 10", S, lambda n, k: n + digit_sum(n) * 10),
    ("+ bits set x 20", S, lambda n, k: n + bin(n).count("1") * 20),
    ("+ log2 x 10", S, lambda n, k: n + int(math.log2(n)) * 10),
    ("Add its reverse", S, lambda n, k: n + int(str(n)[::-1])),
    # --- by gate number ---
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
    ("Append gate number", S, lambda n, k: int(str(n) + str(k))),
    # --- powers ---
    ("Squared", S, lambda n, k: n * n),
    ("Cubed", S, lambda n, k: n ** 3),
    ("n^1.5", S, lambda n, k: n ** 1.5),
    ("Squared, /10", 20, lambda n, k: n * n // 10),
    ("n² + 1", S, lambda n, k: n * n + 1),
    ("n² - n", S, lambda n, k: n * n - n),
    ("Square root x 10", S, lambda n, k: math.isqrt(n) * 10),
    ("Cube root x 20", S, lambda n, k: round(n ** (1 / 3)) * 20),
    ("Next square up", S, lambda n, k: (math.isqrt(n) + 1) ** 2),
    ("Next power of 2", S, lambda n, k: 1 << n.bit_length()),
    ("x bit length", S, lambda n, k: n * n.bit_length()),
    ("x number of digits", S, lambda n, k: n * len(str(n))),
    ("Copy the digits (12 -> 1212)", S, lambda n, k: int(str(n) * 2)),
    # --- linear ---
    ("2n + 1", S, lambda n, k: 2 * n + 1),
    ("2n - 3", S, lambda n, k: 2 * n - 3),
    ("3n - 1", S, lambda n, k: 3 * n - 1),
    ("3n + 1", S, lambda n, k: 3 * n + 1),
    ("5n - 20", S, lambda n, k: 5 * n - 20),
    # --- primes and number tricks ---
    ("Next prime after 2n", S, lambda n, k: next_prime(2 * n)),
    ("Next prime after n x gate", S, lambda n, k: next_prime(n * k)),
    ("Next prime", S, lambda n, k: next_prime(n)),
    ("Collatz, k steps", 27, lambda n, k: collatz(n, k)),
    ("Collatz, 10 steps", 27, lambda n, k: collatz(n, 10)),
    ("x7 mod 1000", S, lambda n, k: (n * 7) % 1000),
    ("n² mod 997", S, lambda n, k: (n * n) % 997),
    ("XOR 170", S, lambda n, k: n ^ 170),
    ("Round up to next 100", S, lambda n, k: (n // 100 + 1) * 100),
    # --- alternating ---
    ("x3 then /2", S, lambda n, k: n * 3 if k % 2 else n // 2),
    ("x10 then /2", S, lambda n, k: n * 10 if k % 2 else n // 2),
    ("+100 then halve", S, lambda n, k: n + 100 if k % 2 else n // 2),
    ("x3 then -10", S, lambda n, k: n * 3 if k % 2 else n - 10),
    ("Square then root", S, lambda n, k: n * n if k % 2 else math.isqrt(n)),
    # --- luck ---
    ("Dice: x1 to x6", S, lambda n, k: n * random.randint(1, 6)),
    ("Coin flip: x2 or /2", S, lambda n, k: n * 2 if random.random() < 0.5 else n // 2),
    ("Random +0 to +100", S, lambda n, k: n + random.randint(0, 100)),
    ("Lucky 7: 1 in 3 for x7, else +1", S, lambda n, k: n * 7 if random.random() < 1 / 3 else n + 1),
    ("Jackpot: 1 in 10 for x100, else -10%", BIG, lambda n, k: n * 100 if random.random() < 0.1 else n * 0.9),
    ("Wild: x0.5 to x3", S, lambda n, k: n * random.uniform(0.5, 3)),
]

assert len({r[0] for r in RULES}) == len(RULES), "rule names must be unique"
