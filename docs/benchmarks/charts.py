# SPDX-License-Identifier: AGPL-3.0-only
"""Check the README comparisons against their move tables and draw self-contained SVGs."""

import argparse
import csv
import gzip
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEST = ROOT / "studies/master-19/validation"
INK = "#15263b"
MUTED = "#465b70"
EC = ("En Croissant", "#9c4e22")
V8 = ("Mute Exchange v8", "#255cc5")
V9 = ("Mute Exchange v9", "#047969")


def read(path):
    with gzip.open(path, "rt") if path.suffix == ".gz" else path.open() as f:
        return list(csv.DictReader(f))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def results(reviews, field, label, positive):
    flags = [r for r in reviews if r[field] == "1"]
    hits = sum(r[label] == positive for r in flags)
    return hits, len(flags) - hits


def chart(title, note, rows):
    description = (
        note
        + ". "
        + " ".join(
            f"{name} had {hits} hits and {fp} false positives." for (name, _), (hits, fp) in rows
        )
    )
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="300" viewBox="0 0 1100 300" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        '<rect width="1100" height="300" rx="16" fill="#f7f9fc"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#15263b">',
    ]

    def text(x, y, label, size, weight=400, color=INK, align="start"):
        parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(label)}</text>'
        )

    def bar(x, y, w, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="24" rx="4" fill="{color}"/>')

    text(32, 43, title, 30, 700)
    text(32, 77, note, 21, 400, MUTED)
    text(32, 128, "Classifier", 22, 700)
    text(316, 128, "Brilliants found", 22, 700)
    text(825, 128, "False positives", 22, 700)
    parts.append(
        '<path d="M32 97H1068 M32 147H1068 M32 215H1068 M790 109V277" fill="none" stroke="#cdd8e5" stroke-width="1.5"/>'
    )
    # Counts in both columns share a zero baseline and scale within each chart.
    unit = 360 / max(max(pair) for _, pair in rows)
    for i, ((name, color), (hits, fp)) in enumerate(rows):
        y = 181 + i * 69
        text(32, y + 8, name, 24, 700, color)
        for x, value in [(316, hits), (825, fp)]:
            bar(x, y - 12, unit * value, color)
            text(round(x + unit * value) + 14, y + 10, f"{value:,}", 29, 700)
    parts.extend(["</g>", "</svg>", ""])
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate both charts")
    args = parser.parse_args()
    moves = read(HERE / "witty-337.csv.gz")
    reviewed = [r for r in moves if r["review_class"] == "brilliant"]
    check(len({(r["game_id"], r["ply"]) for r in moves}) == len(moves) == 10651, "Move keys")
    check(
        len({r["game_id"] for r in moves}) == 337
        and len(reviewed) == 439
        and all(r["review_class"] for r in moves),
        "Benchmark sample",
    )
    first = [
        (model, results(moves, k, "review_class", "brilliant"))
        for model, k in [(EC, "en_croissant"), (V8, "v8")]
    ]
    check(first == [(EC, (99, 21)), (V8, (304, 15))], "Benchmark results")
    other = [r for r in reviewed if r["stockfish_first"] != r["uci"]]
    check(len(other) == 171 and sum(int(r["v8"]) for r in other) == 73, "Top moves")
    moves = read(TEST / "unseen.csv")
    games = {r["game_id"] for r in read(TEST / "unseen-games.csv")}
    check(
        len(games) == 150 and len({(r["game"], r["ply"]) for r in moves}) == len(moves) == 55,
        "Independent sample",
    )
    check(
        all(
            r["game"] in games
            and r["chesscom"] in {"0", "1"}
            and "1" in (r["production"], r["master19"])
            for r in moves
        ),
        "Missing review or award",
    )
    second = [
        (model, results(moves, k, "chesscom", "1"))
        for model, k in [(V8, "production"), (V9, "master19")]
    ]
    check(second == [(V8, (34, 13)), (V9, (38, 10))], "v9 comparison")
    for model, counts in first + second:
        print(model[0], counts[0], "hits,", counts[1], "false positives")
    charts = {
        "en-croissant-v8": chart(
            "En Croissant and Mute Exchange v8",
            "Chess.com Game Review  ·  337 Witty_Alien games  ·  439 Brilliants in 10,651 moves",
            first,
        ),
        "v8-v9": chart(
            "Mute Exchange v8 and v9",
            "Chess.com Game Review  ·  150 independent blitz games  ·  All 55 flagged moves checked",
            second,
        ),
    }
    for name, svg in charts.items():
        path = HERE / (name + ".svg")
        if args.write:
            path.write_text(svg)
        else:
            check(path.read_text() == svg, name)


if __name__ == "__main__":
    main()
