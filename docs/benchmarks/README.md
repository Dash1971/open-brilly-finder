# Comparing Brilliant classifications

[Project overview](../../README.md) · [10,651 move decisions](witty-337.csv.gz) · [Replay code](replay.py) · [Chart generator](charts.py)

## En Croissant and Mute Exchange v8

We asked how closely two open rules reproduce Chess.com’s Brilliant labels when given the same engine evidence. En Croissant provided the starting point for our work. Its own definition rewards a sacrifice that stands out from the alternatives. The comparison covers only the Brilliant badge. It cannot rank the overall quality of either app or say which move *deserves* a badge.

We used all 337 Witty_Alien games from the [original v8 test](../../studies/brilliant-exchange-2026-11-22/METHODS.md#test). The replay covers the player’s **10,651 scored moves**, including moves outside v8’s offer filter. Restricting En Croissant to v8’s candidates would prevent it from recognizing different kinds of sacrifices. We held the input games, side, moves and engine snapshots fixed. This sample represents one player and was held out from v8 training.

![En Croissant found 98 of 416 gallery moves and v8 found 300. Against Game Review the hit counts were 99 and 304, with 21 and 15 false positives respectively.](en-croissant-v8.svg)

| Reference and measure | En Croissant | Mute Exchange v8 |
| --- | ---: | ---: |
| Total Brilliant awards | 120 | 319 |
| Hits among 416 gallery Brilliants | 98 (23.6%) | 300 (72.1%) |
| Awards outside the gallery | 22 | 19 |
| Hits among 439 Game Review Brilliants | 99 (22.6%) | 304 (69.2%) |
| False positives against Game Review | 21 | 15 |
| Game Review Brilliants missed | 340 | 135 |

**Why do the references differ?** The gallery and the saved November 22, 2026 Game Reviews agree on 400 Brilliants. The gallery alone lists 16 and the reviews alone list 39. The review counts here come from joining the [complete move table](../../studies/brilliant-exchange-2026-11-22/data/chesscom-review-moves.csv.gz) to the native snapshots by game ID and one-based ply. A hit means the review called that move Brilliant. A false positive means the classifier awarded it and the review gave it another grade.

The [original v8 report](../../studies/brilliant-exchange-2026-11-22/REPORT.md#what-we-achieved) mentions 28 review-only Brilliants. We could not reproduce that figure from the published rows. We use 39 here, including seven that v8 awarded. This leaves the published 300 gallery hits unchanged.

The original v8 study also reports 12 v8 awards missing from *both* references. For the Game Review comparison we include three more v8 awards listed in the gallery that the review graded differently, giving 15. A gallery omission by itself does not establish a false positive.

### How we ran the rules

- **Engine evidence.** We used the saved Mute Chess Stockfish 19 Fast snapshots with the small network, two root lines, a depth target of 12 and a 500 ms limit. We took the current completed window for both classifiers, without a second confirmation window. This compares the rules under common evidence. The En Croissant app can use different engine settings.
- **En Croissant.** We replayed the [pinned scoring code](../../studies/brilliant-moves/reference/ec-score.ts) and the [archived material test](../../studies/brilliant-moves/reference/current-v2/noSweatClassify.ts) through a [small adapter](en-croissant.mjs). A Brilliant requires a sacrifice, the top move, a gap of more than ten win-chance points over the second move and a loss of at most five points after the move. Only move equality matters, so both sides use UCI. Previous-ply evaluation affects the single exclamation mark only. We skip the material search when even a sacrifice cannot earn a Brilliant. The adapter also checks the Brilliant decision against the archived TypeScript scoring port on every move.
- **Mute Exchange v8.** The replay uses the [standalone production features](../../studies/master-19/runtime/brilliant-exchange-2026-11-22/code/) and [published weights and cutoff](../../studies/brilliant-exchange-2026-11-22/model/mute-exchange-model.json). It checks the model hash and verifies every [published candidate decision](../../studies/brilliant-exchange-2026-11-22/data/heldout-outcomes.csv). It checks for additional awards outside that file.
- **One reason for the difference.** Stockfish’s first choice differed from the played move on 171 of the 439 review Brilliants. En Croissant’s rule requires the first choice. V8 weighed other evidence and recognized 73 of those 171 moves. This explains part of the difference under these settings.

The [CSV](witty-337.csv.gz) contains the game ID, one-based ply, SAN and UCI move, gallery flag, saved review class, Stockfish’s first move in UCI and the two binary award decisions. The review export omits promotion suffixes. The replay checks the origin and destination for those moves and keeps the full promotion from the game record.

## Mute Exchange v8 and v9

The second chart uses different games and engine settings. Compare versions **within each sample**. The two charts cannot establish a direct comparison between En Croissant and v9.

![V8 found 770 and v9 found 883 of 1,073 gallery Brilliants. In 150 independent games, v8 had 34 hits and 13 false positives and v9 had 38 hits and 10 false positives.](v8-v9.svg)

- [Gallery moves](../../studies/master-19/validation/gallery.csv) cover 1,073 known Brilliants across seven accounts and 941 games reused during development. A continuing offer means the same piece was already on offer after the player’s previous turn. We looked up the same game two plies earlier. In 20 of the 66 continuing cases, the earlier move also appeared in the gallery. V8 found 10 of those follow-ups and v9 found 18.
- [Independent decisions](../../studies/master-19/validation/unseen.csv) cover all 55 moves flagged by at least one classifier in [150 games](../../studies/master-19/validation/unseen-games.csv). We checked those moves against Game Review. This supports counts of hits and false positives. The sample cannot tell us how many Brilliants neither model flagged.

See the [v9 report](../../studies/master-19/REPORT.md) for a worked example and the [methods](../../studies/master-19/METHODS.md) for selection, exclusions and engine budgets.

## Reproduce the comparisons

Use a full checkout. From the repository root, Python 3.12 alone can check the counts and verify that both charts match the saved decisions. Add `--write` to regenerate the SVGs.

```sh
python3.12 docs/benchmarks/charts.py
```

For the 337-game classifier replay use Node.js 24 on PATH and the Python chess package. The repository contains the engine snapshots and the JavaScript dependencies. After installing the Python dependency the replay works offline. It reads only the required games from the [indexed archive](../../studies/brilliant-selective-2026-11-06/SOURCE-MANIFEST.json) and verifies each file’s SHA-256. It stages the pinned code in a temporary directory with an explicit TypeScript import path for Node.

```sh
python3.12 -m venv .venv/benchmark
.venv/benchmark/bin/python -m pip install chess==2.0.0
.venv/benchmark/bin/python docs/benchmarks/replay.py
```

The replay compares all 10,651 rows with the published CSV. Use `--out new.csv.gz` to write a new file instead. The [v9 replay instructions](../../studies/master-19/README.md#reproduce-the-results) cover the other comparison.

## Sources

We thank [En Croissant](https://github.com/franciscoBSalgueiro/en-croissant) for its open work. We used the [v0.15.0 scoring reference and material port](../../studies/brilliant-moves/reference/README.md). The [source check](../../studies/brilliant-moves/ec-latest-stable-check.json) records identical upstream scoring and material files for v0.15.1. We make no claim about later releases. The pinned source retains its original license and attribution.

[Earlier comparisons and acknowledgments](../../studies/brilliant-selective-2026-11-06/COMPARISONS.md) · [Third-party notices](../../THIRD_PARTY.md)
