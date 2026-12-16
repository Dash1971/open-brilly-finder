# Comparing Brilliant classifications

[Project overview](../../README.md) · [10,651 move decisions](witty-337.csv.gz) · [Replay code](replay.py) · [Chart generator](charts.py)

## En Croissant and Mute Exchange v8

We asked how closely two open rules reproduce Chess.com’s Brilliant labels when given the same engine evidence. En Croissant provided the starting point for our work. Its own definition rewards a sacrifice that stands out from the alternatives. The comparison covers only the Brilliant badge. It cannot rank the overall quality of either app or say which move *deserves* a badge.

We used all 337 Witty_Alien games from the [original v8 test](../../studies/brilliant-exchange-2026-11-22/METHODS.md#test). The replay covers the player’s **10,651 scored moves**, including moves outside v8’s offer filter. Restricting En Croissant to v8’s candidates would prevent it from recognizing different kinds of sacrifices. We held the input games, side, moves and engine snapshots fixed. This sample represents one player and was held out from v8 training.

Both charts use **Chess.com Game Review** as the sole reference. We count a hit when the classifier and Game Review mark the same move Brilliant. If the classifier awards a Brilliant and Game Review gives the move another grade, we count a false positive.

![Chess.com Game Review confirmed 99 Brilliants for En Croissant and 304 for v8. En Croissant had 21 false positives and v8 had 15.](en-croissant-v8.svg)

We joined the [November 22, 2026 Game Review grades](../../studies/brilliant-exchange-2026-11-22/data/chesscom-review-moves.csv.gz) to the engine snapshots by game ID and one-based ply. Every move in this comparison has a grade. Game Review marked 439 moves Brilliant. En Croissant recognized 99 of them (22.6%) and Mute Exchange v8 recognized 304 (69.2%).

### How we ran the rules

- **Engine evidence.** We used the saved Mute Chess Stockfish 19 Fast snapshots with the small network, two root lines, a depth target of 12 and a 500 ms limit. We took the current completed window for both classifiers, without a second confirmation window. This compares the rules under common evidence. The En Croissant app can use different engine settings.
- **En Croissant.** We replayed the [pinned scoring code](../../studies/brilliant-moves/reference/ec-score.ts) and the [archived material test](../../studies/brilliant-moves/reference/current-v2/noSweatClassify.ts) through a [small adapter](en-croissant.mjs). A Brilliant requires a sacrifice, the top move, a gap of more than ten win-chance points over the second move and a loss of at most five points after the move. Only move equality matters, so both sides use UCI. Previous-ply evaluation affects the single exclamation mark only. We skip the material search when even a sacrifice cannot earn a Brilliant. The adapter also checks the Brilliant decision against the archived TypeScript scoring port on every move.
- **Mute Exchange v8.** The replay uses the [standalone production features](../../studies/master-19/runtime/brilliant-exchange-2026-11-22/code/) and [published weights and cutoff](../../studies/brilliant-exchange-2026-11-22/model/mute-exchange-model.json). It checks the model hash and verifies every [published candidate decision](../../studies/brilliant-exchange-2026-11-22/data/heldout-outcomes.csv). It checks for additional awards outside that file.
- **One reason for the difference.** Stockfish’s first choice differed from the played move on 171 of the 439 review Brilliants. En Croissant’s rule requires the first choice. V8 weighed other evidence and recognized 73 of those 171 moves. This explains part of the difference under these settings.

The [CSV](witty-337.csv.gz) contains the game ID, one-based ply, SAN and UCI move, saved review class, Stockfish’s first move in UCI and the two binary award decisions. The archived gallery flag is retained for compatibility and excluded from both charts. The review export omits promotion suffixes. The replay checks the origin and destination for those moves and keeps the full promotion from the game record.

## Mute Exchange v8 and v9

The second chart uses different games and engine settings. Compare versions **within each sample**. The two charts cannot establish a direct comparison between En Croissant and v9.

![In 150 independent games, Game Review confirmed 34 Brilliants for v8 and 38 for v9. V8 had 13 false positives and v9 had 10.](v8-v9.svg)

The [paired decisions](../../studies/master-19/validation/unseen.csv) cover all 55 moves flagged by either classifier in [150 independent games](../../studies/master-19/validation/unseen-games.csv). Game Review confirmed 33 moves that both versions flagged, one flagged only by v8 and five flagged only by v9. We can count hits and false positives. We can’t calculate the percentage of all Brilliants found because we didn’t check every unflagged move.

For the two examples in the project overview, see [the games](../../studies/master-19/validation/unseen.pgn) and the paired decisions for game `186322569138` at plies 46 and 48 and game `187272452492` at ply 65.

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
