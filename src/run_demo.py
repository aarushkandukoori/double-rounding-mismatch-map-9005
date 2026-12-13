"""Double rounding mismatch sweep. A toy illustration on synthetic data.

Inspired by Saiki et al., When Double Rounding is Correct (arXiv:2610.09005).

The toy asks a narrow question. If we round a value first to p + k bits and
then to p bits, how often does the answer differ from rounding once to p
bits? It sweeps the number of extra intermediate bits k for a few rounding
mode pairs, on two kinds of synthetic inputs.

1. Random reals: 60-bit random significands in [1, 2), a stand-in for
   results that need many bits.
2. Exact products: every product of two 8-bit significands. Each exact
   product fits in 16 bits, so once p + k >= 2p the intermediate format
   contains every exact result and the first rounding changes nothing.

All choices here (p = 8, k up to 12, sample count, seed, mode pairs) are
the toy's own. Nothing here reproduces or tests any published number.

Standard library only: integer rounding on Python ints, figure drawn by the
small PNG writer in png_plot.py.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rounding import (N_BITS, count_differences, reference_check,  # noqa: E402
                      round_to_precision)
from png_plot import Axes, Canvas  # noqa: E402

P_TARGET = 8
K_VALUES = list(range(0, 13))
N_RANDOM = 200_000
SEED = 0
# (intermediate mode, final mode)
CONFIGS = [("RNE", "RNE"), ("RTO", "RNE"), ("RNE", "RTZ"), ("RTZ", "RTZ")]
# Gray level (0 black, 255 white), dash pattern in pixels, marker shape.
STYLES = {
    ("RNE", "RNE"): dict(gray=0, dash=None, marker="o"),
    ("RTO", "RNE"): dict(gray=90, dash=(9, 5), marker="s"),
    ("RNE", "RTZ"): dict(gray=50, dash=(2, 4), marker="^"),
    ("RTZ", "RTZ"): dict(gray=140, dash=(9, 4, 2, 4), marker="x"),
}
LINTHRESH = 1e-5  # symlog y axis: linear below this, log above


def label(cfg):
    """Readable label for a mode pair."""
    return cfg[0] + " then " + cfg[1]


def random_reals():
    """Seeded random 60-bit significands in [1, 2)."""
    rng = random.Random(SEED)
    top = 1 << (N_BITS - 1)
    return [top | rng.getrandbits(N_BITS - 1) for _ in range(N_RANDOM)]


def exact_products(p):
    """All exact products of two p-bit significands, normalized onto the grid."""
    sig = range(1 << (p - 1), 1 << p)
    out = []
    for a in sig:
        for b in sig:
            prod = a * b
            # A product has 2p or 2p - 1 bits. Shift so the leading bit sits at bit 59.
            if prod >= 1 << (2 * p - 1):
                out.append(prod << (N_BITS - 2 * p))
            else:
                out.append(prod << (N_BITS + 1 - 2 * p))
    return out


def sweep(m, configs):
    """Mismatch rate for each mode pair and each k.

    Direct roundings are computed once per final mode and each intermediate
    rounding once per (mode, k), then shared by the pairs that use it.
    """
    direct = {f: round_to_precision(m, P_TARGET, f) for f in sorted({c[1] for c in configs})}
    inter_modes = sorted({c[0] for c in configs})
    counts = {cfg: [] for cfg in configs}
    for k in K_VALUES:
        for inter in inter_modes:
            first = round_to_precision(m, P_TARGET + k, inter)
            for cfg in configs:
                if cfg[0] != inter:
                    continue
                second = round_to_precision(first, P_TARGET, cfg[1])
                counts[cfg].append(count_differences(direct[cfg[1]], second))
    n = len(m)
    return {cfg: [c / n for c in counts[cfg]] for cfg in configs}


def zero_from(rates):
    """Smallest k in the sweep from which every rate is zero, or -1 if none."""
    first = -1
    for k, r in zip(K_VALUES, rates):
        if r == 0.0:
            if first < 0:
                first = k
        else:
            first = -1
    return first


def symlog(y):
    """Symmetric-log style axis transform for y >= 0, linear below LINTHRESH."""
    if y <= LINTHRESH:
        return y / LINTHRESH
    return 1.0 + math.log10(y / LINTHRESH)


def make_figure(rand_rates, prod_rates, path):
    """Two-panel black and white figure of mismatch rate against extra bits."""
    canvas = Canvas(900, 550)
    canvas.text(450, 8, "Double rounding to p = %d bits via p + k bits (synthetic, toy model)"
                % P_TARGET, 0, 2, "center")

    y_ticks = [0.0, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0]
    y_labels = ["0", "1E-5", "1E-4", "1E-3", "1E-2", "1E-1", "1"]
    x_ticks = K_VALUES[::2]
    x_labels = [str(k) for k in x_ticks]

    axes = []
    for box in ((100, 62, 440, 470), (545, 62, 885, 470)):
        ax = Axes(canvas, box, (-0.5, 12.5), (-0.25, 6.15), symlog)
        ax.grid(x_ticks, y_ticks)
        axes.append(ax)
    left, right = axes

    for cfg in CONFIGS:
        left.plot(K_VALUES, rand_rates[cfg], **STYLES[cfg])

    rand_style = dict(gray=150, dash=(7, 4), marker="o", marker_size=3)
    prod_style = dict(gray=0, dash=None, marker="D")
    right.vline(P_TARGET, gray=0, dash=(2, 3), width=1)
    right.plot(K_VALUES, rand_rates[("RNE", "RNE")], **rand_style)
    right.plot(K_VALUES, prod_rates[("RNE", "RNE")], **prod_style)
    note_x = right.x_px(P_TARGET) + 5
    note_y = right.y_px(3e-5)
    for i, line in enumerate(("k = p:", "intermediate", "holds every", "product")):
        canvas.text(note_x, note_y + 10 * i, line, 0, 1)

    for ax in axes:
        ax.frame()
        ax.xticks(x_ticks, x_labels)
        ax.yticks(y_ticks, y_labels)
        ax.xlabel("extra intermediate bits k")
    left.title("Random 60-bit values")
    right.title("All %d-bit x %d-bit products" % (P_TARGET, P_TARGET))
    canvas.text_vertical(22, (62 + 470) // 2, "mismatch rate", 0, 2)

    left.legend([(label(cfg), STYLES[cfg]) for cfg in CONFIGS])
    right.legend([("random values, RNE then RNE", rand_style),
                  ("exact products, RNE then RNE", prod_style)])

    canvas.text(450, 532, "Mismatch rate = share of inputs where rounding via p + k bits "
                "differs from rounding once. Y axis linear below 1e-5, log above.",
                0, 1, "center")
    canvas.save_png(path)


def main():
    os.makedirs("results", exist_ok=True)

    ref_bad = reference_check()
    if ref_bad != 0:
        raise SystemExit("rounding self-check failed: %d disagreements" % ref_bad)

    m_rand = random_reals()
    m_prod = exact_products(P_TARGET)
    rand_rates = sweep(m_rand, CONFIGS)
    prod_rates = sweep(m_prod, [("RNE", "RNE")])

    # Two facts that must hold in this toy, checked rather than assumed.
    assert max(rand_rates[("RTZ", "RTZ")]) == 0.0, "truncation should compose"
    assert all(r == 0.0 for k, r in zip(K_VALUES, prod_rates[("RNE", "RNE")])
               if k >= P_TARGET), "exact products should fit at 2p bits"

    k_idx = {k: i for i, k in enumerate(K_VALUES)}
    results = {
        "p_target": P_TARGET,
        "n_random": len(m_rand),
        "n_products": len(m_prod),
        "rand_rne_rne_k2": round(rand_rates[("RNE", "RNE")][k_idx[2]], 6),
        "rand_rne_rne_k12": round(rand_rates[("RNE", "RNE")][k_idx[12]], 6),
        "rand_rne_rtz_k2": round(rand_rates[("RNE", "RTZ")][k_idx[2]], 6),
        "rand_rtz_rtz_max": round(max(rand_rates[("RTZ", "RTZ")]), 6),
        "rand_rto_rne_zero_from_k": zero_from(rand_rates[("RTO", "RNE")]),
        "rand_rne_rne_zero_from_k": zero_from(rand_rates[("RNE", "RNE")]),
        "prod_rne_rne_k4": round(prod_rates[("RNE", "RNE")][k_idx[4]], 6),
        "prod_rne_rne_zero_from_k": zero_from(prod_rates[("RNE", "RNE")]),
        "ref_check_mismatches": ref_bad,
    }
    with open(os.path.join("results", "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    make_figure(rand_rates, prod_rates, os.path.join("results", "figure.png"))

    print("Toy double rounding sweep (synthetic data), target precision p = %d" % P_TARGET)
    print("Mismatch rate on %d random values, by extra bits k:" % len(m_rand))
    for cfg in CONFIGS:
        cells = " ".join("%.1e" % r for r in rand_rates[cfg])
        print("  %-14s %s" % (label(cfg), cells))
    cells = " ".join("%.1e" % r for r in prod_rates[("RNE", "RNE")])
    print("Exact products (%d pairs), RNE then RNE:" % len(m_prod))
    print("  %-14s %s" % ("", cells))
    print("k values: %s" % K_VALUES)
    print("Zero from k (-1 means not within sweep): RTO then RNE %d, "
          "RNE then RNE random %d, RNE then RNE products %d"
          % (results["rand_rto_rne_zero_from_k"], results["rand_rne_rne_zero_from_k"],
             results["prod_rne_rne_zero_from_k"]))
    print("Wrote results/results.json and results/figure.png")


if __name__ == "__main__":
    main()
