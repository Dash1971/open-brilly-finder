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


def results(gallery, reviews, field, label):
    hits = sum(int(r[field]) for r in gallery)
    flags = [r for r in reviews if r[field] == "1"]
    matches = sum(
        r[label] == "brilliant" if label == "review_class" else r[label] == "1" for r in flags
    )
    return hits, matches, len(flags) - matches


def chart(title, gallery_note, review_note, reference, rows):
    description = " ".join(
        f"{name} found {g} of {reference} gallery Brilliants and had {h} review matches and {f} false positives."
        for (name, _), (g, h, f) in rows
    )
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="338" viewBox="0 0 1100 338" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        '<rect width="1100" height="338" rx="16" fill="#f7f9fc"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#15263b">',
    ]

    def text(x, y, label, size, weight=400, color=INK, align="start"):
        parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(label)}</text>'
        )

    def bar(x, y, w, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="13" rx="4" fill="{color}"/>')

    text(30, 42, title, 30, 700)
    parts.append(
        '<path d="M30 62H1070 M613 81V313 M30 226H1070" fill="none" stroke="#cdd8e5" stroke-width="1.5"/>'
    )
    text(30, 99, "Gallery Brilliants found", 23, 700)
    text(30, 126, gallery_note, 19, 400, MUTED)
    text(742, 99, "Game Review hits", 23, 700, INK, "middle")
    text(858, 126, review_note, 19, 400, MUTED, "middle")
    text(976, 99, "False positives", 23, 700, INK, "middle")
    for i, ((name, color), (gallery, hits, fp)) in enumerate(rows):
        y = 180 + i * 89
        text(30, y, name, 24, 700, color)
        text(352, y, f"{gallery:,} / {reference:,}", 22, 400, INK, "middle")
        text(582, y, f"{gallery / reference:.1%}", 27, 700, color, "end")
        bar(30, y + 14, 552, "#dfe6ef")
        bar(30, y + 14, 552 * gallery / reference, color)
        text(742, y + 7, str(hits), 35, 700, color, "middle")
        text(976, y + 7, str(fp), 35, 700, color, "middle")
    parts.extend(["</g>", "</svg>", ""])
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate both charts")
    args = parser.parse_args()
    moves = read(HERE / "witty-337.csv.gz")
    gallery = [r for r in moves if r["gallery_brilliant"] == "1"]
    reviewed = [r for r in moves if r["review_class"] == "brilliant"]
    check(len({(r["game_id"], r["ply"]) for r in moves}) == len(moves) == 10651, "Move keys")
    check(
        len({r["game_id"] for r in moves}) == 337 and len(gallery) == 416 and len(reviewed) == 439,
        "Benchmark sample",
    )
    check(
        sum(int(r["gallery_brilliant"]) for r in reviewed) == 400
        and sum(int(r["v8"]) for r in reviewed if r["gallery_brilliant"] == "0") == 7,
        "Gallery and review overlap",
    )
    first = [
        (model, results(gallery, moves, k, "review_class"))
        for model, k in [(EC, "en_croissant"), (V8, "v8")]
    ]
    check(first == [(EC, (98, 99, 21)), (V8, (300, 304, 15))], "Benchmark results")
    other = [r for r in reviewed if r["stockfish_first"] != r["uci"]]
    check(len(other) == 171 and sum(int(r["v8"]) for r in other) == 73, "Top moves")
    g = read(TEST / "gallery.csv")
    u = read(TEST / "unseen.csv")
    check(
        len(g) == 1073 and len(read(TEST / "unseen-games.csv")) == 150 and len(u) == 55,
        "v9 samples",
    )
    second = [
        (model, results(g, u, k, "chesscom")) for model, k in [(V8, "production"), (V9, "master19")]
    ]
    check(second == [(V8, (770, 34, 13)), (V9, (883, 38, 10))], "v9 comparison")
    for kind, counts in [
        ("direct", (777, 604, 663)),
        ("indirect", (228, 144, 179)),
        ("continuing", (66, 22, 41)),
    ]:
        rows = [r for r in g if r["kind"] == kind]
        check(
            (len(rows), *(sum(int(r[k]) for r in rows) for k in ["production", "master19"]))
            == counts,
            kind,
        )
    keys = {(r["game"], int(r["ply"])) for r in g}
    doubles = [r for r in g if r["kind"] == "continuing" and (r["game"], int(r["ply"]) - 2) in keys]
    check(
        len(doubles) == 20
        and sum(int(r["master19"]) for r in doubles) == 18
        and sum(int(r["production"]) for r in doubles) == 10,
        "Successive awards",
    )
    print(first, second, sep="\n")
    charts = {
        "en-croissant-v8": chart(
            "En Croissant and Mute Exchange v8",
            "337 Witty_Alien games  ·  416 labeled moves",
            "Same games  ·  439 labeled Brilliants",
            len(gallery),
            first,
        ),
        "v8-v9": chart(
            "Mute Exchange v8 and v9",
            "941 games  ·  7 players  ·  1,073 labeled moves",
            "150 independent games  ·  55 moves checked",
            len(g),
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
