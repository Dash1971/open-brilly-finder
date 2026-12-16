# Research evidence

[Research datasets](../data/README.md) · [Mute Exchange v9 archive](../data/master-19/README.md) · [Independent refits and checksums](REPRODUCIBILITY.md)

[Compare En Croissant with production v8 and see the v8 and v9 results](benchmarks/README.md). The benchmark includes the saved decisions, replay code and both charts.

## Mute Exchange v9 · Research candidate

Read the [Mute Exchange v9 report](../studies/master-19/REPORT.md) for the comparison with v8 on the same moves. The [reproduction guide](../studies/master-19/README.md) includes the weights, a refit from the ordered training data and a replay of both classifiers. See [methods and data](../studies/master-19/METHODS.md) for sample boundaries and [integration](../studies/master-19/INTEGRATION.md) for the remaining work in both apps.

## Mute Exchange v8 · Production model

Start with the **[illustrated report](../studies/brilliant-exchange-2026-11-22/REPORT.md)** for what Mute Exchange v8 achieves and how it works.

| What you need | Where to find it |
| --- | --- |
| Exact award rule, trained model and reproduction | [Algorithm and reproduction](../studies/brilliant-exchange-2026-11-22/README.md) |
| Data, training and test boundaries, limits | [Methods](../studies/brilliant-exchange-2026-11-22/METHODS.md) |
| Chess.com review labels, per move | [Review table](../studies/brilliant-exchange-2026-11-22/data/chesscom-review-moves.csv.gz) |
| Every candidate with features and labels | [Candidate table](../studies/brilliant-exchange-2026-11-22/data/candidates.csv.gz) |
| Per-move outcomes on the test games | [Held-out outcomes](../studies/brilliant-exchange-2026-11-22/data/heldout-outcomes.csv) |
| Annotated games | [Seven-account PGN](../studies/brilliant-selective-2026-11-06/data/seven-accounts-last-12-months-chesscom-brilliants.pgn) |
| Other open-source approaches | [Comparison notes](../studies/brilliant-selective-2026-11-06/COMPARISONS.md) |

## Research appendix

The previous classifier, Mute Selective, is documented in its [own study](../studies/brilliant-selective-2026-11-06/REPORT.md), with the gallery collection, the 1,000-game native test and the complete scientific archive. Mute Exchange v8 reuses its games, labels and test sample.

The [archived research index](HISTORICAL-RESEARCH-INDEX.md) lists the individual investigations, alternative methods and earlier models. Their original results are preserved for reproducibility. The report and algorithm linked above describe the selected model.

[Data guide](DATA.md) · [Attribution](../THIRD_PARTY.md)
