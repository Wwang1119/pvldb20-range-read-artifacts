#!/usr/bin/env python3
"""Rational elimination and polynomial interpolation checks for Paper 02 #P-completeness reductions."""
from fractions import Fraction as Q
import json
from math import comb
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled (do not pass -O).")

HERE = Path(__file__).resolve().parent


def read_json(name: str):
    return json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))


def solve_linear(matrix, rhs):
    rows = [list(map(Q, row + [v])) for row, v in zip(matrix, rhs)]
    n = len(rows)
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        rows[j] = [x / rows[j][j] for x in rows[j]]
        for i in range(n):
            if j != i:
                c = rows[i][j]
                rows[i] = [a - c * b for a, b in zip(rows[i], rows[j])]
    return [r[-1] for r in rows]


if __name__ == "__main__":
    examples = read_json("count2")
    assert [d["N"] for d in examples] == [2, 6, 8]
    for d in examples:
        n = d["N"]
        assert len(d["answers"]) == 2*n and d["first_p"] == n
        mat, rhs = [], []
        for p, bad in enumerate(d["answers"], n):
            mat.append([comb(p, i) * 3 ** (p - i) for i in range(n)] + [comb(p, i) for i in range(n)])
            rhs.append(4 ** (n + p) - (2 ** (3 * n + 2 * p) - bad))
        tails = [4**n] + solve_linear(mat, rhs)[:n] + [0]
        coeff = [a - b for a, b in zip(tails, tails[1:])]
        pm = sum(c * Q(-1, 3) ** i for i, c in enumerate(coeff)) / Q(-4, 9) ** (n // 2)
        assert coeff == d["coefficients"] and pm == d["direct_matchings"]
        print(f"[02-width-slack] Theorem 7.1 degree-2 graph={d['graph']}: {len(mat)} queries -> perfect_matchings={pm}")

    d = read_json("count2-promise")
    for r in d["physical"].values():
        assert r["three"] + r["other"] - r["overlap"] == r["loss"]
    overlap = lambda k: d["physical"][k]["overlap"]
    assert 25 * overlap("2") - overlap("line_plus_path") == 10
    assert [row["vertices"] for row in d["interpolation"]] == [6, 8]
    for case in d["interpolation"]:
        n, e = case["vertices"], case["edges"]
        mat, rhs = [], []
        assert len(case["values"]) == n//2 + 1
        prev, cur = 0, 1
        for r, row in enumerate(case["values"], 1):
            prev, cur = cur, 5 * cur - prev
            x = Q(-1, (6 * cur - 3 * prev) ** 2)
            y = Q(3) ** (n - e) * row["U"] / cur**e / (6 - 3 * Q(prev, cur)) ** n
            assert row["r"] == r and x == Q(row["x"]) and y == Q(row["value"])
            mat.append([x**i for i in range(n // 2 + 1)])
            rhs.append(y)
        m = solve_linear(mat, rhs)
        assert m == case["matchings"]
        print(f"[02-width-slack] Theorem 7.3 promise-1 vertices={n}: matching_counts={list(map(int, m))}")
