"""Synthetic contract witnesses and exact release report tests."""
from copy import deepcopy
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from release import at, check, frontier, no_duplicates

if not __debug__:
    raise RuntimeError("Run with assertions enabled (do not pass -O).")

HERE = Path(__file__).resolve().parent
M = 4 * 1024**2
HEADROOM = 64 * 1024


def layout(order, widths):
    offset, fields = 0, {}
    for c in order:
        end = offset + widths[c]
        fields[c] = [[offset, end]]
        offset = end
    return fields


def enumerate_partitions(spans):
    """Independent small witness check, only when the whole span fits M.

    Any grouping of required fields fits the peak. A cut separates two
    consecutive fields. Overlap never helps here, since each component
    can be read in one request. This never expands the 65,537-byte field.
    """
    assert spans[-1][1] - spans[0][0] <= M
    points = set()
    for cuts in product((False, True), repeat=len(spans) - 1):
        begin, cost = spans[0][0], 0
        for i, split in enumerate(cuts):
            if split:
                cost += spans[i][1] - begin
                begin = spans[i+1][0]
        points.add((1 + sum(cuts), cost + spans[-1][1] - begin))
    return sorted((k, b) for k, b in points
                  if not any(r <= k and v <= b and (r, v) != (k, b) for r, v in points))


def contracts(old, new, widths, expected):
    """Full protection, one extra on all subsets, and zero extra on singles."""
    labels = old.replace("X", "")
    layouts = {"original": layout(old, widths), "candidate": layout(new, widths)}
    full, spare, single = True, True, True
    seen, vertices, omissions = 0, 0, 0
    witness = {}
    for size in range(1, len(labels) + 1):
        for keep in combinations(labels, size):
            fronts = []
            for fields in layouts.values():
                spans = sorted(fields[c][0] for c in keep)
                f = enumerate_partitions(spans)
                assert frontier(spans, M) == f, (old, new, keep, spans, f)
                fronts.append(f)
            before, after = fronts
            seen += 1
            for k, b in before:
                j = min(r for r, v in after if v <= b)
                vertices += 1
                if size == len(labels):
                    full &= j <= k
                spare &= j <= k + 1
                if j > k + 1:
                    witness["spare"] = ("".join(sorted(keep)), b, k, j)
            if size == len(labels) - 1:
                omissions += 1
                cap = sum(widths[c] for c in keep) + HEADROOM
                k, j = (min(r for r, v in f if v <= cap) for f in fronts)
                single &= j <= k
                if j > k:
                    witness["single"] = ("".join(sorted(keep)), cap, k, j)
    assert seen == 2**len(labels) - 1 and omissions == len(labels)
    assert (full, spare, single, witness) == expected, (old, new, full, spare, single, witness)
    # release.py covers full + single. The all-subset guarantee is separate.
    data = dict(peak=M, extra=HEADROOM, groups=[dict(
        id="synthetic", layouts=layouts,
        templates=[dict(id="q", fields=list(labels), single=True)])])
    out = check(data)["layouts"]["candidate"]
    assert out["intact_bad"] == 0 and out["passes"] == single
    assert out["single_batches"] == omissions and out["single_bad"] == int(not single)
    if not single:
        failure, = out["failures"]
        assert (failure["omit"], failure["required"], failure["limit"],
                failure["old_min"], failure["new_min"], failure["extra_beyond_limit"]
                ) == ("B", 2, 65538, 1, 2, 1)
    print(f"{old}->{new}: subsets={seen}, old vertices={vertices}, singles={omissions}, "
          f"full/spare/single={(full, spare, single)}, witnesses={witness}")


def verify_witnesses():
    w = dict(A=1, B=2, C=3, X=1)
    old, new = (sorted(layout(s, w)[c][0] for c in "ABC") for s in ("ABXC", "AXBC"))
    assert frontier(old, 7) == frontier(new, 7) == [(1, 7), (2, 6)]
    assert [at(frontier(spans, 3), 6)[0] for spans in (old, new)] == [2, 3]
    print("ABXC->AXBC: zero-overread requests at M=3: 2->3")
    contracts("ACBX", "ABCX", dict(A=1, B=65537, C=1, X=1),
              (True, True, False, {"single": ("AC", 65538, 1, 2)}))
    contracts("ABCDEX", "ADBECX", dict.fromkeys("ABCDEX", 1),
              (True, False, True, {"spare": ("ABC", 3, 1, 3)}))


# Hand-derived from the physical offsets in synthetic_example.json.
PASS = dict(intact_batches=1, intact_at_zero=1, intact_bad=0, single_batches=3,
            single_requests=4, fewer_equal_more=[0, 3, 0], single_bad=0,
            failures=[], passes=True)
FAIL = dict(intact_batches=1, intact_at_zero=2, intact_bad=1, single_batches=3,
            single_requests=5, fewer_equal_more=[0, 2, 1], single_bad=1,
            passes=False, failures=[
                dict(group="synthetic_group_0", template="q_trio", omit=None,
                     required=13, limit=13, old_min=1, new_min=2,
                     old_frontier=[[1, 13]], new_frontier=[[2, 13]],
                     new_min_bytes_at_old_count=None, extra_beyond_limit=None,
                     impossible_even_without_total_cap=True),
                dict(group="synthetic_group_0", template="q_trio", omit="c2",
                     required=8, limit=10, old_min=1, new_min=2,
                     old_frontier=[[1, 8]], new_frontier=[[1, 12], [2, 8]],
                     new_min_bytes_at_old_count=12, extra_beyond_limit=2,
                     impossible_even_without_total_cap=False)])


def invoke(path, status, expected):
    cmd = [sys.executable, "-B", str(HERE / "release.py"), str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == status, (status, proc.returncode, proc.stderr)
    if status == 2:
        assert not proc.stdout and expected in proc.stderr and "Traceback" not in proc.stderr
    else:
        assert not proc.stderr
        report = json.loads(proc.stdout, object_pairs_hook=no_duplicates)
        assert report == expected, (report, expected)


def verify_cli():
    example = HERE / "synthetic_example.json"
    data = json.loads(example.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)
    expected = dict(peak=16, extra=2, layouts=dict(original=PASS, safe_candidate=PASS))
    invoke(example, 1, dict(expected, layouts={**expected["layouts"], "fragile_candidate": FAIL}))
    del data["groups"][0]["layouts"]["fragile_candidate"]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "gate.json"
        invoke(path, 2, "error:")
        path.write_text(json.dumps(data), encoding="utf-8")
        invoke(path, 0, expected)
        bad_inputs = [
            ('{"peak":3,"peak":4}', "duplicate key"),
            (json.dumps(dict(data, peak=True)), "expected peak > 0"),
            (json.dumps(dict(data, extra=-1)), "expected extra >= 0"),
        ]
        for spans, error in [([[0, 4]], "overlap"), ([[9, 10]], "different logical fields"),
                             ([[-1, 3]], "bad half-open"), ([[9, 9]], "bad half-open")]:
            bad = deepcopy(data)
            bad["groups"][0]["layouts"]["safe_candidate"]["c0"] = spans
            bad_inputs.append((json.dumps(bad), error))
        for text, error in bad_inputs:
            path.write_text(text, encoding="utf-8")
            invoke(path, 2, error)
    # Fragmented field. The first lost old point is *not* at zero overread.
    split = dict(peak=4, extra=0, groups=[dict(
        id="g", templates=[dict(id="q", fields=["a"], single=False)],
        layouts={"original": {"a": [[0, 1], [2, 3]]}, "candidate": {"a": [[0, 1], [3, 4]]}}
    )])
    r = check(split)["layouts"]["candidate"]
    f, = r["failures"]
    assert not r["passes"] and r["intact_bad"] == 1
    assert (f["required"], f["limit"], f["new_min_bytes_at_old_count"]) == (2, 3, 4)
    print(f"CLI: 1 pass (exit 0), 1 expected failure (exit 1, two exact witnesses), "
          f"{len(bad_inputs) + 1} invalid/missing (exit 2)")
