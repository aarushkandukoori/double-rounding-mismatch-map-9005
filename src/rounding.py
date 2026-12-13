"""Toy integer rounding helpers. A toy illustration on synthetic data.

A positive real in [1, 2] is stored as an integer m on a fixed grid. The
integer m stands for the value m / 2**(N_BITS - 1), with N_BITS = 60, so a
value in [1, 2) has its leading bit at position 59. Rounding to q bits of
precision keeps the top q bits of that grid and returns the rounded value
on the same grid, so results at different precisions can be compared with
plain integer equality.

Everything uses plain Python integers, which are exact at any width, so
the grid values (and the carry value 2**60) need nothing beyond the
standard library.

This models a single binade only. It ignores exponents, subnormals,
overflow and special values. It is a teaching toy, not a number library.
"""
from fractions import Fraction
import math
import random

N_BITS = 60
MODES = ("RNE", "RTZ", "RTO")  # nearest-even, toward zero, round to odd


def round_to_precision(m, q, mode):
    """Round a list of non-negative grid integers m to q significant bits.

    Returns a new list of rounded values on the same 60-bit grid. A carry
    out of the binade (for example 1.111 rounding up to 2.0) gives the grid
    value 2**60, which stands for exactly 2.0.
    """
    s = N_BITS - q  # number of grid bits dropped
    if s <= 0:
        return list(m)
    unit = 1 << s
    mask = unit - 1
    keep = ~mask  # clears the dropped bits
    if mode == "RTZ":
        return [x & keep for x in m]
    if mode == "RTO":
        # Truncate, then force the last kept bit to 1 if anything was dropped.
        return [((x & keep) | unit) if (x & mask) else x for x in m]
    if mode == "RNE":
        # Adding (half - 1) plus the last kept bit carries into the kept part
        # exactly when the remainder is above half, or equal to half with an
        # odd last kept bit. That is round half to even.
        bias = (unit >> 1) - 1
        return [(x + bias + ((x >> s) & 1)) & keep for x in m]
    raise ValueError("unknown mode " + str(mode))


def double_round(m, p, k, inter_mode, final_mode):
    """Round to p + k bits with inter_mode, then to p bits with final_mode."""
    first = round_to_precision(m, p + k, inter_mode)
    return round_to_precision(first, p, final_mode)


def count_differences(a, b):
    """Number of positions where two equal-length lists differ."""
    return sum(1 for x, y in zip(a, b) if x != y)


def mismatch_count(m, p, k, inter_mode, final_mode):
    """Count values where double rounding differs from direct rounding to p bits."""
    direct = round_to_precision(m, p, final_mode)
    twice = double_round(m, p, k, inter_mode, final_mode)
    return count_differences(direct, twice)


def _reference_round(m_int, q, mode):
    """Slow exact reference using Fraction, used only as a self-check."""
    value = Fraction(m_int, 2 ** (N_BITS - 1))
    scaled = value * 2 ** (q - 1)  # integer part now has q bits
    if mode == "RNE":
        r = round(scaled)  # Fraction rounds half to even
    elif mode == "RTZ":
        r = math.floor(scaled)
    else:
        r = math.floor(scaled)
        if r != scaled and r % 2 == 0:
            r += 1
    return Fraction(r, 2 ** (q - 1))


def reference_check(n_samples=1500, seed=123):
    """Compare the fast integer rounding with the Fraction reference.

    Returns the number of disagreements (expected to be zero).
    """
    rng = random.Random(seed)
    top = 1 << (N_BITS - 1)
    m = [top | rng.getrandbits(N_BITS - 1) for _ in range(n_samples)]
    # Add some exact midpoints and grid points, which are the delicate cases.
    shift = N_BITS - 9
    for i in range(200):
        m[i] = (m[i] >> shift) << shift
    # Edge cases: exactly 1, just below 2, and a 9-bit midpoint that carries to 2.
    m += [top, top + 1, (1 << N_BITS) - 1, (1 << N_BITS) - (1 << shift)]
    bad = 0
    for mode in MODES:
        for q in (4, 8, 9, 10, 16, 20):
            fast = round_to_precision(m, q, mode)
            for x, y in zip(m, fast):
                if Fraction(y, 2 ** (N_BITS - 1)) != _reference_round(x, q, mode):
                    bad += 1
    return bad
