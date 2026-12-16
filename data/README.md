# Research datasets

Choose the source by the kind of label you need. The studies overlap, so adding their row counts can double-count moves. Use the game ID and one-based ply to identify a move.

| Study | Where to start | What was saved |
| --- | --- | --- |
| Mute Exchange v8 | [Game Review moves](../studies/brilliant-exchange-2026-11-22/data/chesscom-review-moves.csv.gz) · [Candidates](../studies/brilliant-exchange-2026-11-22/data/candidates.csv.gz) | Full review classes for 77,696 moves in 1,005 games and a separate candidate table |
| Mute Selective | [Seven-account data](../studies/brilliant-selective-2026-11-06/data/) · [Scientific archive index](../studies/brilliant-selective-2026-11-06/SOURCE-MANIFEST.json) | 7,019 annotated games, 8,298 gallery Brilliants and supporting experiments |
| Mute Exchange v9 | [Move tables, PGNs and development archive](master-19/README.md) · [Training features](../studies/master-19/training/features.csv.gz) | Gallery membership, sampled games, saved Brilliant checks, predictions and training evidence |

See the [data guide](../docs/DATA.md) for label definitions and [rebuild instructions](../docs/REPRODUCIBILITY.md) for fitting the models offline. Each study keeps its original files and evaluation boundaries.
