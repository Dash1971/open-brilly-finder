# SPDX-License-Identifier: AGPL-3.0-only
"""Alternate order to measure two implementations in separate warm workers."""

import sys, json, subprocess, os, argparse
from pathlib import Path

root = Path(__file__).resolve().parents[1]
if len(sys.argv) > 1 and sys.argv[1] in {"--fast-worker", "--frozen-worker"}:
    version = sys.argv[1][2:-7]
    base = Path(os.environ["OBF_" + version])
    folder = "runtime" if (base / "runtime").is_dir() else "studies"
    sys.path.insert(0, str(base / folder / "brilliant-master-v19"))
    import master19 as app
    from firstpass import FirstPass
    from master18 import search, controls
    from engine_pass import SF
    import chess.pgn, io
    from collections import Counter
    from time import perf_counter as now

    model, policy = app.load()
    runner = FirstPass()
    if version == "fast":
        search.init(workers=2)
    else:
        search.init()
    from threading import Lock

    lock = Lock()
    orig = SF.search

    def instrument(self, fen, multipv=1, searchmoves=None, nodes=200000):
        key = fen, multipv, tuple(searchmoves or ()), nodes
        t = now()
        out = orig(self, fen, multipv, searchmoves, nodes)
        dt = now() - t
        with lock:
            a["deep_seconds"] += dt
            a["nodes"] += nodes
            a["deep_calls"] += 1
            if key in seen:
                a["repeats"] += 1
            seen.add(key)
        return out

    SF.search = instrument
    import chess.engine

    analyze = chess.engine.SimpleEngine.analyse

    def measure(self, *args, **kwargs):
        t = now()
        out = analyze(self, *args, **kwargs)
        a["shared_seconds"] += now() - t
        a["depth_calls"] += 1
        return out

    chess.engine.SimpleEngine.analyse = measure
    fv = controls.v6ref.v6_features

    def feature_time(*args):
        t = now()
        out = fv(*args)
        a["feature_seconds"] += now() - t
        return out

    controls.v6ref.v6_features = feature_time
    try:
        for line in sys.stdin:
            game = chess.pgn.read_game(io.StringIO(json.loads(line)))
            seen = set()
            a = Counter()
            t = now()
            outcome = list(app.optimized(game, model, policy, "both", runner))
            a["wall"] = now() - t
            print(json.dumps([outcome, a]), flush=True)
    finally:
        runner.quit()
        if version == "fast":
            search.shutdown()
        else:
            search.engine.cmd("quit")
            search.engine.p.wait(timeout=5)
else:
    import chess.pgn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "original",
        nargs="?",
        default=root,
        type=Path,
        help="Optional directory for the one-worker runner, defaults to this study",
    )
    parser.add_argument("--output", type=Path, default=Path("new-timing.jsonl"))
    args = parser.parse_args()
    os.environ["OBF_fast"] = str(root)
    os.environ["OBF_frozen"] = str(args.original.resolve())
    workers = {
        v: subprocess.Popen(
            [sys.executable, "-B", __file__, "--" + v + "-worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        for v in ["fast", "frozen"]
    }
    try:
        with (root / "validation/unseen.pgn").open() as games, args.output.open("w") as data:
            for i in range(25):
                g = chess.pgn.read_game(games)
                raw = json.dumps(str(g)) + "\n"
                if not i:
                    for w in workers.values():
                        w.stdin.write(raw)
                        w.stdin.flush()
                        json.loads(w.stdout.readline())
                stats = {}
                preds = {}
                for v in ["fast", "frozen"] if i % 2 else ["frozen", "fast"]:
                    w = workers[v]
                    w.stdin.write(raw)
                    w.stdin.flush()
                    preds[v], stats[v] = json.loads(w.stdout.readline())
                assert preds["fast"] == preds["frozen"], (i, preds)
                for field in ("nodes", "deep_calls", "depth_calls", "repeats"):
                    assert stats["fast"].get(field, 0) == stats["frozen"].get(field, 0)
                print(json.dumps([g.headers["Link"].split("/")[-1], stats]), file=data, flush=True)
    finally:
        for w in workers.values():
            w.stdin.close()
            w.wait(timeout=15)

    import statistics

    records = [json.loads(line)[1] for line in args.output.read_text().splitlines()]
    assert len(records) == 25
    for version in ("frozen", "fast"):
        values = [r[version]["wall"] - r[version].get("shared_seconds", 0) for r in records]
        print(
            version,
            "mean excluding depth-12",
            statistics.mean(values),
            "median",
            statistics.median(values),
            "standalone",
            statistics.mean(r[version]["wall"] for r in records),
        )
