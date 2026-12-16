# SPDX-License-Identifier: AGPL-3.0-only
"""Replay the pinned En Croissant rule and Mute Exchange v8 on the same native reviews."""

import argparse, csv, gzip, hashlib, io, json, shutil, subprocess, sys, tarfile, tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EC = ROOT / "studies/brilliant-moves/reference"
NATIVE = ROOT / "studies/brilliant-selective-2026-11-06"
V8 = ROOT / "studies/brilliant-exchange-2026-11-22"
DEPS = ROOT / "archive/research/brilliants-prospective-v7-2026-11-03/sources/dependencies"
# Use the standalone production feature extractor to avoid the original training caches.
sys.path[:0] = [
    str(ROOT / "studies/master-19/runtime" / V8.name / "code"),
    str(V8),
    str(V8 / "code"),
]
from native_replay import evidence
from reproduce import score, MODEL_SHA
from v6ref import v6_features


def check(ok, message):
    if not ok:
        raise ValueError(message)


def archived_games(ids):
    files = json.loads((NATIVE / "SOURCE-MANIFEST.json").read_text())["files"]
    batches = defaultdict(dict)
    for item in files:
        src = Path(item["source"])
        if (
            src.parts[1] == "brilliant-fresh-witty-2026-11-06"
            and src.parent.name.startswith("assessment-")
            and src.stem in ids
            and src.suffix == ".json"
        ):
            batches[item["archive"]][item["member"]] = item
    seen = set()
    for archive, items in batches.items():
        with tarfile.open(NATIVE / archive, "r|gz") as tar:
            for entry in tar:
                if entry.name not in items:
                    continue
                raw = tar.extractfile(entry).read()
                item = items.pop(entry.name)
                check(hashlib.sha256(raw).hexdigest() == item["published_sha256"], entry.name)
                game = json.loads(raw)
                gid = str(game["game_id"])
                check(game["complete"] and gid in ids and gid not in seen, gid)
                seen.add(gid)
                yield game
        check(not items, archive)
    check(seen == ids, "Incomplete game coverage")


def croissant(inputs):
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        modules = dest / "node_modules"
        shutil.copytree(DEPS / "chessops", modules / "chessops")
        shutil.copytree(DEPS / "badrap-result", modules / "@badrap/result")
        shutil.copy(EC / "ec-score.ts", dest)
        shutil.copy(EC / "current-v2/core.ts", dest)
        src = (EC / "current-v2/noSweatClassify.ts").read_text()
        # Resolve the original one-line core re-export for Node's TypeScript loader.
        (dest / "noSweatClassify.ts").write_text(src.replace("'./noSweatCore'", "'./core.ts'"))
        (dest / "package.json").write_text('{"type":"module"}')
        shutil.copy(HERE / "en-croissant.mjs", dest)
        return json.loads(
            subprocess.check_output(
                ["node", "en-croissant.mjs"], cwd=dest, input=json.dumps(inputs).encode()
            )
        )


def replay():
    blob = (V8 / "model/mute-exchange-model.json").read_bytes()
    check(hashlib.sha256(blob).hexdigest() == MODEL_SHA, "v8 weights")
    model = json.loads(blob)
    with (V8 / "data/heldout-outcomes.csv").open() as f:
        recorded = {(r["game_id"], int(r["ply"])): r for r in csv.DictReader(f)}
    ids = {gid for gid, _ in recorded}
    check(len(ids) == 337, "Unexpected held-out games")
    with gzip.open(V8 / "data/chesscom-review-moves.csv.gz", "rt") as f:
        reviews = {
            (r["game_id"], int(r["ply"])): r for r in csv.DictReader(f) if r["game_id"] in ids
        }
    rows, inputs = [], []
    excluded = 0
    for game in archived_games(ids):
        gid = str(game["game_id"])
        moves = game["move_outcomes"]
        snaps = game["initial"]
        for i, m in enumerate(moves):
            if not (m["account_own_move"] and m["scored_player"]):
                continue
            if m["position_overlap_excluded"]:
                excluded += 1
                continue
            key = gid, i + 1
            review = reviews[key]
            # The Game Review table omits the promotion suffix. Retain the full native UCI.
            check(
                m["ply"] == i + 1
                and (
                    m["uci"] == review["uci"]
                    or (len(m["uci"]) == 5 and "=" in m["san"] and m["uci"][:4] == review["uci"])
                )
                and m["mover"].lower() == "witty_alien",
                key,
            )
            sb, sa = snaps[i]["current"], snaps[i + 1]["current"]
            fen = m["fen_before"]
            uci = m["uci"]
            before, after = evidence(sb, sa, fen.split()[1] == "w")
            inputs.append(
                dict(
                    fen=fen,
                    after=m["fen_after"],
                    uci=uci,
                    lines=sb["lines"][:2],
                    reply=sa["lines"][0],
                )
            )
            features = v6_features(
                moves[i - 1]["fen_before"] if i else None, fen, uci, before, after
            )
            v8 = 0
            gal = int(m["gallery_positive"])
            grade = review["chesscom_class"]
            if features is not None:
                v8 = int(
                    score(model, [features[name] for name in model["features"]]) >= model["cutoff"]
                )
            ref = recorded.pop(key, None)
            if ref:
                check(
                    [
                        ref[x]
                        for x in (
                            "uci",
                            "gallery_brilliant",
                            "chesscom_review_today",
                            "exchange_brilliant",
                        )
                    ]
                    == [uci, str(gal), grade, str(v8)],
                    key,
                )
            else:
                check(not v8 and not gal, key)
            rows.append([gid, i + 1, m["san"], uci, gal, grade, sb["lines"][0]["moves"][0], v8])
    check(not recorded, "Unmatched published decisions")
    for row, ec in zip(rows, croissant(inputs), strict=True):
        row.append(ec)
    print(
        len(rows),
        "scored moves,",
        excluded,
        "overlap exclusions,",
        sum(r[4] for r in rows),
        "gallery Brilliants",
    )
    for j, name in [(8, "En Croissant"), (7, "Mute Exchange v8")]:
        flags = [r for r in rows if r[j]]
        print(
            name,
            len(flags),
            "awards,",
            sum(r[4] for r in flags),
            "gallery hits,",
            sum(r[5] == "brilliant" for r in flags),
            "review hits,",
            sum(r[5] != "brilliant" for r in flags),
            "false positives against review,",
            sum(not r[4] and r[5] != "brilliant" for r in flags),
            "outside both",
        )
    data = io.StringIO()
    writer = csv.writer(data, lineterminator="\n")
    writer.writerow(
        "game_id ply san uci gallery_brilliant review_class stockfish_first v8 en_croissant".split()
    )
    writer.writerows(sorted(rows))
    return data.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, help="Write a new .csv.gz instead of comparing with the published rows"
    )
    args = parser.parse_args()
    data = replay()
    if args.out:
        with args.out.open("xb") as f:
            f.write(gzip.compress(data, mtime=0))
    else:
        check(data == gzip.decompress((HERE / "witty-337.csv.gz").read_bytes()), "Decisions differ")
        print("Matched all published decisions")
