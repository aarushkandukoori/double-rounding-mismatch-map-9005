# Mapping When Double Rounding Goes Wrong in a Toy Binade

A toy sweep that counts how often rounding first to p plus k bits and then to p bits disagrees with rounding once, for several rounding mode pairs, on random values and on all exact products of two 8-bit significands.

Inspired by Saiki et al., When Double Rounding is Correct (arXiv:2610.09005). This is a small toy illustration on synthetic data. It is not a reproduction of the paper,
it does not use the paper's data, and it says nothing about the paper's own results.

Project page: https://aarushkandukoori.github.io/double-rounding-mismatch-map-9005/

## Run it

    pip install numpy matplotlib
    python3 src/run_demo.py

It generates its own synthetic data with fixed seeds, runs in under a minute, prints a summary and writes
`results/results.json` and `results/figure.png`. Two runs give identical numbers.

## What it showed (synthetic data, one toy setup)

| result | value |
|---|---|
| Target precision (bits) | 8 |
| Number of random synthetic values | 200000 |
| Number of exact 8-bit products checked | 16384 |
| Nearest even twice, mismatch rate, 2 extra bits | 0.12499 |
| Nearest even twice, mismatch rate, 12 extra bits | 0.000125 |
| Nearest even then truncate, mismatch rate, 2 extra bits | 0.126055 |
| Truncate twice, highest mismatch rate | 0.0 |
| Odd then nearest even, zero from (extra bits) | 2 |
| Nearest even twice, zero from (extra bits, -1 = never) | -1 |
| Products, nearest even twice, rate at 4 extra bits | 0.02887 |
| Products, nearest even twice, zero from (extra bits) | 8 |
| Mismatches against exact reference (count) | 0 |

- In this toy run, rounding to odd first and then to nearest even gave the same answer as direct 8-bit rounding on all 200000 random values once the intermediate format had 2 extra bits.
- Rounding to nearest even twice kept producing some mismatches across the whole sweep. The rate fell from 0.12499 at 2 extra bits to 0.000125 at 12 extra bits, but it never reached zero.
- Rounding to nearest even and then truncating behaved in a similar way, with a mismatch rate of 0.126055 at 2 extra bits. Truncating twice never gave a mismatch at any setting (maximum rate 0.0).
- For all 16384 exact products of two 8-bit significands, rounding to nearest even twice mismatched at a rate of 0.02887 with 4 extra bits. Mismatches stopped from 8 extra bits on, which is where the intermediate format can hold every exact product.
- A self-check compared the integer rounding code with an exact fraction reference and found 0 mismatches.

## Limits

- This is a toy illustration on synthetic data that the code generates. It uses one random seed, one binade and one target precision of 8 bits.
- It does not use the paper's data and is not a test of the paper's method or results. The sweep only goes up to 12 extra bits.

## Proposal

A one-page proposal for a small follow-up project is in `docs/proposal.pdf`.

## License

MIT. Made by Aarush Kandukoori, Carnegie Mellon University. Contact: akanduko@andrew.cmu.edu
