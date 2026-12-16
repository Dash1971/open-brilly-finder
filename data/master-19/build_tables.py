# SPDX-License-Identifier: AGPL-3.0-only
"""Rebuild the public research tables from the restored Master 19 working files."""

from pathlib import Path
import argparse, csv, gzip, io, json
from contextlib import contextmanager
import chess.pgn


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def checksum(moves):
    h = 0
    for c in " ".join(moves):
        h = (31 * h + ord(c)) & 0xFFFFFFFF
    return f"{h:08x}"


@contextmanager
def compressed(path):
    with gzip.GzipFile(filename=str(path), mode="wb", mtime=0) as dst:
        with io.TextIOWrapper(dst, encoding="utf-8", newline="") as text:
            yield text


def writer(f, fields):
    out = csv.writer(f, lineterminator="\n")
    out.writerow(fields.split())
    return out


def pgn(g, f):
    for k in list(g.headers):
        if k not in (
            "White",
            "Black",
            "WhiteElo",
            "BlackElo",
            "Event",
            "Date",
            "Site",
            "Round",
            "Link",
            "Result",
            "TimeControl",
            "StudySide",
            "StudyGroup",
        ):
            del g.headers[k]
    f.write(
        g.accept(chess.pgn.StringExporter(headers=True, variations=False, comments=False)) + "\n\n"
    )


def gallery(root, out):
    split = json.loads((root / "nineteen/split.json").read_text())
    accounts = {name: k for k in ["dev", "cal", "test"] for name in split[k]}
    exclude = set(json.loads((root / "nineteen/excluded.json").read_text()))
    labels = {
        (r["gid"], int(r["ply"])): r
        for r in read(root / "nineteen/inventory.csv")
        if r["subset"] in ("test", "dev", "cal")
    }
    test = {(r["gid"], int(r["ply"])): r for r in read(root / "nineteen/test-scores.csv")}
    keys = set()
    with (
        compressed(out / "gallery-moves.csv.gz") as f,
        compressed(out / "gallery-games.pgn.gz") as p,
        (out / "gallery-accounts.csv").open("w") as a,
        (out / "gallery-labels.csv").open("w") as b,
    ):
        moves = writer(
            f,
            "group game_id ply player color mover_elo san uci gallery_brilliant production supporting_award candidate_kind master19_score master19_award excluded_id",
        )
        by_player = writer(a, "group player games moves labeled production_hits master19_hits")
        awards = writer(
            b, "group game_id ply player san uci candidate_kind production master19_award"
        )
        for name, group in sorted(accounts.items()):
            folder = root / "large/gallery"
            ref = {(r["game_id"], int(r["ply"])): r for r in read(folder / (name + ".csv"))}
            played = hit = prod = new = 0
            entries = json.loads((folder / (name + ".json")).read_text())
            for gid, side, elo, plies, raw in entries:
                check(gid not in keys, gid)
                keys.add(gid)
                game = chess.pgn.read_game(io.StringIO(raw))
                check(
                    not game.errors
                    and game.headers["Link"].endswith("/" + gid)
                    and game.headers[side.title()].lower() == name
                    and int(game.headers[side.title() + "Elo"]) == elo >= 2400,
                    gid,
                )
                game.headers["StudySide"] = side
                game.headers["StudyGroup"] = group
                pgn(game, p)
                for i, n in enumerate(game.mainline(), 1):
                    if (i % 2 == 1) != (side == "white"):
                        continue
                    key = gid, i
                    r = ref.pop(key)
                    y = int(i in plies)
                    check(n.san() == r["san"] and int(r["reference"]) == y, key)
                    kind = labels.get(key, {}).get("kind", "")
                    result = test.get(key, {})
                    m = result.get("new", "0") if group == "test" else ""
                    moves.writerow(
                        [
                            group,
                            gid,
                            i,
                            name,
                            side,
                            elo,
                            n.san(),
                            n.move.uci(),
                            y,
                            r["production"],
                            r["master18"],
                            kind,
                            result.get("p", ""),
                            m,
                            int(gid in exclude),
                        ]
                    )
                    if y:
                        check(kind, key)
                        awards.writerow(
                            [group, gid, i, name, n.san(), n.move.uci(), kind, r["production"], m]
                        )
                        prod += int(r["production"])
                        new += int(m or 0)
                        hit += 1
                    played += 1
            check(not ref, name)
            by_player.writerow(
                [group, name, len(entries), played, hit, prod, new if group == "test" else ""]
            )
    check(
        len(keys) == 2989
        and sum(int(r["labeled"]) for r in read(out / "gallery-accounts.csv")) == 3413,
        "gallery totals",
    )


def review_map(w, d, ids):
    if d == "headtohead":
        return dict(zip(ids, (w / "headtohead/grades.txt").read_text().split(), strict=True))
    if d == "large":
        files = [w / "large/fp-reviews.txt", w / "nineteen/new-reviews.txt"]
    else:
        files = [w / d / "grades.txt"]
    return dict(
        line.split() for path in files for line in path.read_text().splitlines() if line.strip()
    )


def games(w, out):
    pred = {}
    for file in sorted((w / "compact").glob("fast-replay-?.jsonl")):
        for line in file.read_text().splitlines():
            group, gid, _, calls = json.loads(line)
            pred[group, gid] = {i: (u, san, score, v) for i, u, san, score, v in calls}
    check(len(pred) == 450, "candidate trace")
    keys = set()
    with (
        compressed(out / "sample-moves.csv.gz") as f,
        compressed(out / "sample-games.pgn.gz") as p,
        (out / "sample-games.csv").open("w") as m,
    ):
        moves = writer(
            f,
            "sample game_id ply color player mover_elo san uci review_brilliant review_source production master19_score master19_award",
        )
        manifest = writer(
            m,
            "sample game_id drawn white black white_elo black_elo plies review_source brilliant_plies",
        )
        for d, group, grades in [
            ("headtohead", "control", None),
            ("large", "development-a", "development1"),
            ("confirm", "development-b", "development2"),
            ("final19", "independent", "unseen"),
        ]:
            where = w / d
            records = read(where / "matches.csv")
            marks = review_map(w, d, [r["game_id"] for r in records])
            flagged = {}
            if grades:
                flagged = {
                    (r["game"], int(r["ply"])): r
                    for r in read(w / "compact/next/validation" / (grades + ".csv"))
                }
            files = (
                sorted(where.glob("flags?.csv"))
                if d in ["confirm", "final19"]
                else [where / "verified.csv"]
            )
            scores = {(r["game"], int(r["ply"])): r for file in files for r in read(file)}
            with (where / "matches.pgn").open() as stream:
                for r in records:
                    g = chess.pgn.read_game(stream)
                    gid = r["game_id"]
                    check(
                        gid not in keys and not g.errors and g.headers["Link"].endswith("/" + gid),
                        gid,
                    )
                    keys.add(gid)
                    g.headers["StudyGroup"] = group
                    pgn(g, p)
                    seq = [n.san() for n in g.mainline()]
                    check(len(seq) == int(r["plies"]), gid)
                    h, *badges = marks.pop(gid, "missing").split(",")
                    check(h == checksum(seq) or (h in ("zero", "missing") and not badges), gid)
                    source = (
                        "unchecked" if h == "missing" else "zero" if h == "zero" else "sequence"
                    )
                    positives = set()
                    for entry in badges:
                        index, san = entry.split(":")
                        i = int(index)
                        check(seq[i - 1] == san and i not in positives, entry)
                        positives.add(i)
                    manifest.writerow(
                        [
                            group,
                            gid,
                            r["drawn"],
                            r["white"],
                            r["black"],
                            r["white_elo"],
                            r["black_elo"],
                            len(seq),
                            source,
                            " ".join(map(str, sorted(positives))),
                        ]
                    )
                    calls = pred.pop((d, gid)) if grades else {}
                    for i, n in enumerate(g.mainline(), 1):
                        side = "white" if i % 2 else "black"
                        elo = int(g.headers[side.title() + "Elo"])
                        key = gid, i
                        row = scores.pop(key)
                        check(
                            elo >= 2400
                            and row["san"] == seq[i - 1]
                            and row.get("uci", n.move.uci()) == n.move.uci(),
                            key,
                        )
                        y = int(i in positives) if source != "unchecked" else ""
                        if row.get("ref", "") != "":
                            check(int(row["ref"]) == y, key)
                        prod = int(row["production"])
                        u, san, score, v = calls.pop(
                            i, (n.move.uci(), n.san(), "", 0 if grades else "")
                        )
                        check(n.move.uci() == u and seq[i - 1] == san, key)
                        if grades and (prod or v):
                            expected = flagged.pop(key)
                            check(
                                (prod, v, y)
                                == tuple(
                                    int(expected[k]) for k in ["production", "master19", "chesscom"]
                                ),
                                key,
                            )
                        moves.writerow(
                            [
                                group,
                                gid,
                                i,
                                side,
                                g.headers[side.title()],
                                elo,
                                san,
                                u,
                                y,
                                source,
                                prod,
                                score,
                                v,
                            ]
                        )
                    check(not calls, gid)
            check(not marks and not scores and not flagged, d)
    check(len(keys) == 498 and not pred, "random game coverage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("restored", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    gallery(args.restored / "work", args.output)
    games(args.restored / "work", args.output)


if __name__ == "__main__":
    main()
