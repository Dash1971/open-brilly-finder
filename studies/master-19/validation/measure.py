# SPDX-License-Identifier: AGPL-3.0-only
"""Verify all six forests and measure Python allocations using tracemalloc."""

import json, gc, tracemalloc, time, sys, statistics
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "runtime"
sys.path.insert(0, str(root / "brilliant-master-v11"))
from pack import unpack, read_asset, PackedForest

assets = [
    root / r["asset"][:-3]
    for r in json.load(open(root.parent / "validation/weights.json"))
    if r["asset"].endswith(".obf.gz")
]


def measure(compact):
    gc.collect()
    tracemalloc.start()
    models = [unpack(read_asset(p), compact=compact) for p in assets]
    gc.collect()
    now, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del models
    times = []
    for i in range(5):
        gc.collect()
        t = time.perf_counter()
        a = [unpack(read_asset(p), compact=compact) for p in assets]
        times.append(time.perf_counter() - t)
        del a
    return dict(retained=now, peak=peak, median_seconds=statistics.median(times))


def check(a, b):
    global nodes, trees
    if isinstance(b, PackedForest):
        assert len(a) == len(b.roots)
        for t, root in zip(a, b.roots):
            trees += 1
            for j, is_leaf in enumerate(t["leaf"]):
                nodes += 1
                c = b.codes[root + j]
                if is_leaf:
                    assert not c and t["v"][j] == b.numbers[b.links[root + j]]
                else:
                    assert c and t["f"][j] == b.features[c - 1] and t["t"][j] == b.numbers[c - 1]
                    assert t["l"][j] == j + 1 and root + t["r"][j] == b.links[root + j]
    elif isinstance(b, dict):
        assert a.keys() == b.keys()
        for k in b:
            check(a[k], b[k])
    elif isinstance(b, list):
        for x, y in zip(a, b, strict=True):
            check(x, y)
    else:
        assert a == b


nodes = trees = 0
for path in assets:
    blob = read_asset(path)
    check(unpack(blob), unpack(blob, compact=True))
stats = dict(trees=trees, nodes=nodes, expanded=measure(False), compact=measure(True))
print(stats)
