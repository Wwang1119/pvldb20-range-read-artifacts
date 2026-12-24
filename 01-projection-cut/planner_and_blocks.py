#!/usr/bin/env python3
"""Self-contained fixed-peak frontier, consecutive-block, and witness checks for Paper 01."""
import copy
from itertools import permutations, product
import json
from pathlib import Path
import subprocess
import sys

from release import check, frontier, loss, no_duplicates

if not __debug__:
    raise RuntimeError("Run with assertions enabled (do not pass -O).")

HERE = Path(__file__).resolve().parent


def all_reads_oracle(n: int, peak: int):
    """Exact byte-mask oracle allowing overlapping, repeated, and gap-only reads."""
    reads = [
        (length, ((1 << length) - 1) << start)
        for start in range(n)
        for length in range(1, min(peak, n - start) + 1)
    ]
    dp = [{0: 0}]
    for _ in range(n):
        row = {}
        for mask, volume in dp[-1].items():
            for length, rmask in reads:
                key, val = mask | rmask, volume + length
                if key not in row or val < row[key]:
                    row[key] = val
        dp.append(row)
    return dp


def brute_frontier(dp, need: int):
    out = []
    for k, row in enumerate(dp):
        best = min((v for mask, v in row.items() if (mask & need) == need), default=None)
        if best is not None and (not out or best < out[-1][1]):
            out.append((k, best))
    return out


def packed_spans(order, widths, subset):
    pos = 0
    spans = []
    keep = set(subset)
    for col in order:
        w = widths[col]
        if col in keep:
            spans.append((pos, pos + w))
        pos += w
    return spans


def dominates_all_budgets(old_front, new_front) -> bool:
    for k_old, b_old in old_front:
        k_new = next(k for k, v in new_front if v <= b_old)
        if k_new > k_old:
            return False
    return True


def consecutive_block_test(old_order, new_order, widths, proj, peak: int) -> bool:
    """Theorem 3.2: ALL nonempty subsets T <= S retain all feasible (K, B) at fixed M
    iff every consecutive block Q_ij = {s_i, ..., s_j} of S admits a new plan at
    (ceil(H_ij / M), H_ij)."""
    seq = [c for c in old_order if c in proj]
    for i in range(len(seq)):
        for j in range(i + 1, len(seq)):
            block = seq[i : j + 1]
            old_spans = packed_spans(old_order, widths, block)
            h_ij = old_spans[-1][1] - old_spans[0][0]
            k_cap = (h_ij + peak - 1) // peak
            new_f = frontier(packed_spans(new_order, widths, block), peak)
            k_new = next((k for k, v in new_f if v <= h_ij), None)
            if k_new is None or k_new > k_cap:
                return False
    return True


def verify_seven_byte_oracle():
    n, checked = 7, 0
    for peak in range(1, n + 2):
        dp = all_reads_oracle(n, peak)
        for need in range(1, 1 << n):
            spans = [(i, i + 1) for i in range(n) if (need >> i) & 1]
            assert frontier(spans, peak) == brute_frontier(dp, need)
            checked += 1
    assert checked == 1016
    return checked


def verify_consecutive_block_theorem():
    """Exhaustively check Theorem 3.2 on all permutations, projections S, subsets T <= S,
    peaks, and {1,2}^d through d=4."""
    cases = 0
    passed = 0
    pairwise_false_accepts = 0
    for d in range(1, 5):
        ref = tuple(range(d))
        nonempty_masks = list(range(1, 1 << d))
        mask_to_set = {m: {c for c in ref if (m >> c) & 1} for m in nonempty_masks}
        submasks = {
            m: [sub for sub in nonempty_masks if (sub & m) == sub]
            for m in nonempty_masks
        }
        for widths in product((1, 2), repeat=d):
            total_len = sum(widths)
            for perm in permutations(ref):
                for peak in range(1, total_len + 1):
                    # Precompute single-subset dominance for all 2^d - 1 subsets
                    sub_ok = {}
                    for m, sset in mask_to_set.items():
                        old_f = frontier(packed_spans(ref, widths, sset), peak)
                        new_f = frontier(packed_spans(perm, widths, sset), peak)
                        sub_ok[m] = dominates_all_budgets(old_f, new_f)
                    for m, proj in mask_to_set.items():
                        exact_all_subsets_ok = all(sub_ok[sub] for sub in submasks[m])
                        block_ok = consecutive_block_test(ref, perm, widths, proj, peak)
                        assert exact_all_subsets_ok == block_ok
                        # Check pairwise-only test on adjacent pairs in old order of proj
                        seq = [c for c in ref if c in proj]
                        pair_ok = True
                        for idx in range(len(seq) - 1):
                            pmask = (1 << seq[idx]) | (1 << seq[idx + 1])
                            if not sub_ok[pmask]:
                                pair_ok = False
                                break
                        if pair_ok and not exact_all_subsets_ok:
                            pairwise_false_accepts += 1
                        cases += 1
                        passed += int(exact_all_subsets_ok)
    assert cases > 0 and pairwise_false_accepts > 0
    return cases, passed, pairwise_false_accepts


def verify_cap_and_incomparability_witnesses():
    # 1. Three-chunk cap-sensitivity witness: ABXC -> AXBC with (w_A, w_B, w_C) = (1, 2, 3), X optional, S={A,B,C}.
    # Uncapped frontiers match for every w_X > 0, yet at peak M=3 and B=U=6, old runs (3, 3) use 2 reads
    # while new runs (1, 5) require 1 + ceil(5/3) = 3 reads.
    w = {"A": 1, "B": 2, "X": 1, "C": 3}
    old_o = ("A", "B", "X", "C")
    new_o = ("A", "X", "B", "C")
    req = {"A", "B", "C"}
    assert frontier(packed_spans(old_o, w, req), 100) == frontier(packed_spans(new_o, w, req), 100)
    f_old_m3 = frontier(packed_spans(old_o, w, req), 3)
    f_new_m3 = frontier(packed_spans(new_o, w, req), 3)
    assert loss(f_old_m3, f_new_m3, 6) is not None

    # 2. Gate edge cases and synthetic CLI run
    small = dict(
        peak=4,
        extra=0,
        groups=[
            dict(
                id="g",
                templates=[dict(id="ordinary", fields=["a"], single=False)],
                layouts={"original": {"a": [[0, 1], [2, 3]]}, "candidate": {"a": [[0, 1], [3, 4]]}},
            )
        ],
    )
    rep = check(small)["layouts"]["candidate"]
    assert not rep["passes"] and rep["intact_bad"] == 1
    for bad_spans in ([[0, 1], [0, 1]], [[0, 1]], [[-1, 0], [2, 3]], [[0, 1], [3, 3]]):
        x = copy.deepcopy(small)
        x["groups"][0]["layouts"]["candidate"]["a"] = bad_spans
        try:
            check(x)
        except ValueError:
            continue
        raise AssertionError("Invalid spans accepted")
    try:
        json.loads('{"peak":3,"peak":4}', object_pairs_hook=no_duplicates)
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate JSON key accepted")

    proc = subprocess.run(
        [sys.executable, "-B", str(HERE / "release.py"), str(HERE / "synthetic_example.json")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1, proc.stderr
    out = json.loads(proc.stdout)
    assert out["layouts"]["safe_candidate"]["passes"] is True
    assert out["layouts"]["fragile_candidate"]["passes"] is False


if __name__ == "__main__":
    n7 = verify_seven_byte_oracle()
    cases, passed, pair_bad = verify_consecutive_block_theorem()
    verify_cap_and_incomparability_witnesses()
    print(
        f"[01-projection-cut] PASS: {n7} 7-byte frontiers, "
        f"{cases} exhaustive d=4 Theorem 3.2 cases ({passed} pass, {pair_bad} pairwise-only false accepts), "
        f"ABXC->AXBC cap witness, and release.py CLI gate checks."
    )
