# Mute Exchange v9 study design and data

[Report](REPORT.md) · [Reproduction](README.md) · [Integration](INTEGRATION.md)

We tested whether Mute Exchange v9 could recognize more Brilliants than v8 without increasing false positives. Both models drew on master-level play. For this comparison, we scored both versions on the same moves in completed standard games. We required a PGN rating of at least 2400 for the mover, with no title requirement or minimum rating for the opponent.

## Training data

The [training matrix](training/features.csv.gz) contains 12,592 distinct game and ply pairs across 5,802 games, including 6,604 positives. All movers were rated at least 2400. Rows are in the exact fitting order.

| Source | Candidates | Positives | Label |
| --- | ---: | ---: | --- |
| Archive with a Game Review grade | 1,504 | 774 | Brilliant in the review |
| Archive without a review grade | 6,963 | 3,888 | Listed in the gallery |
| Additional training galleries | 4,125 | 1,942 | Listed in the gallery |

The archive comes from the [v8 training pool](../brilliant-exchange-2026-11-22/METHODS.md). That study included gallery players and some of their opponents. Matching its [training candidates](../brilliant-exchange-2026-11-22/data/candidates.csv.gz) to the [game headers](../brilliant-selective-2026-11-06/data/seven-accounts-last-12-months-chesscom-brilliants.pgn) by game ID and ply gives 32,768 of 33,037 moves by players rated at least 2400. For v9 we applied that rating cutoff to every training row and selected offers with a net cost and available engine evidence.

Where a review grade was present, it took priority. **Absence from a gallery is a proxy negative.** This introduces label noise. A fresh review can disagree with a saved gallery. The training mix deliberately concentrates on offers and does not estimate the prevalence of Brilliants in ordinary games.

The first six fields are game ID, one-based ply, group, target, mover rating and source. Only the following 423 columns enter the final classifier, in order as 32-bit floats. The target is one for a Brilliant and zero otherwise. The model receives no player name, rating, game identifier, game result, later move or Chess.com grade as a feature. A search variation is a hypothetical continuation generated at that position.

We shuffled 23 additional gallery accounts by a fixed seed of 19260, allocating 11 to training, five to calibration and seven to evaluation. The [account lists](training/split.json) call these groups dev, cal and test. The control and random entries mean both colors were scored. We checked repeated position and move pairs across splits and recorded [nine excluded game IDs](training/excluded.json). The final training table shares no game ID with either reported evaluation sample. The held-out galleries had influenced development through aggregate results and repeated evaluation. They are a reused holdout for the final classifier.

The [fit](training/train.py) uses CatBoost 1.2.8 with binary log loss, 500 depth-six trees, learning rate 0.075, L2 leaf penalty 3.5, 64 borders, random strength 0.55 and seed 19. The earlier supporting models remain fixed. A high score describes the model's decision on this selected training population. It is not a calibrated estimate for all chess moves.

## Scoring protocol

1. After a move, enumerate legal captures of non-pawn pieces. Follow legal exchanges on the same square, choosing the least valuable recapturer. A gain of two or more pawns for the opponent identifies an offer. For the final model, the largest gain must exceed the value the mover just captured or gained through promotion.
2. Search the pre-move position with native Stockfish 18, MultiPV 2 and a 100,000-node budget. From the post-move position, restrict replies to captures on offered target squares for 45,000 nodes, then all other replies for 65,000 nodes. Omit an empty reply set. Each process uses one thread and a 64 MB hash. The supporting path can request additional searches.
3. Extract [board and search evidence](runtime/brilliant-master-v19/evidence19.py) and [same-player context](runtime/brilliant-master-v19/context19.py). Evaluate the final forest. A supporting award survives at a score of at least 0.60. A new award needs at least 0.85, a net loss of at least two pawns and a best alternative no greater than +150 centipawns for the mover. See the [policy](runtime/brilliant-master-v19/policy19.json).
4. If both possible supporting decisions lead to the same outcome, skip that supporting check. Otherwise evaluate the entire chain of earlier same-color offers back to the first gap, including offers that miss the final filter. The supporting detector is internal to Mute Exchange v9. Mute Exchange v8 serves only as the production benchmark.

The research comparison uses the [production JSON](../brilliant-exchange-2026-11-22/model/mute-exchange-model.json) and a Python feature implementation. It feeds production and the supporting path the same fixed-depth Stockfish 19 small-network evidence, with two root lines at depth 12 and no time cap. Mute Exchange v9 also uses the native searches above. The comparison measures classifier outputs before app-specific confirmation, book display and annotation rules. The original production report measured a different setting.

## Gallery results by player

| Gallery account | Labeled moves | v8 hits | v9 hits |
| --- | ---: | ---: | ---: |
| grigorgrigorov | 140 | 95 | 124 |
| leon009 | 65 | 50 | 56 |
| luckygraaf | 32 | 24 | 22 |
| manubibi | 358 | 260 | 290 |
| sargsyan_shant | 67 | 49 | 55 |
| sergiochess83 | 83 | 54 | 64 |
| sicilianalwayswins | 328 | 238 | 272 |
| **Total** | **1,073** | **770** | **883** |

We scored the gallery owner’s moves in [941 games](validation/gallery.pgn.gz). The StudySide header specifies the side. The [label table](validation/gallery.csv) contains one row per known Brilliant. A direct offer puts the moved piece at risk. An indirect offer leaves another piece exposed. A continuing offer takes precedence if the selected piece was also on offer two plies earlier, tracking its previous square if it moved. For multiple targets we select the greatest exchange gain, breaking ties by piece type. Two labeled moves failed the common offer test.

The [saved gallery inputs](validation/gallery-features.csv.gz) contain 2,214 candidates with the supporting decision, 423 features, final score and award. Six gallery labels did not reach this final scoring step and count as misses. The [per-game check](validation/gallery-parity.csv) compares the frozen and optimized implementations. We do not count unlisted gallery awards as confirmed false positives.

## Independent games

We drew accounts from a pool of master-level players encountered in public Chess.com game archives. Within that pool we randomized account and game order, filtered known accounts, games and repeated candidate positions, then selected five eligible games per account. This is a sample from that pool, not a uniform draw from every Chess.com master. The [manifest](validation/unseen-games.csv) gives 30 sampled accounts and 174 distinct participants. All 150 games were rated standard blitz in November 2026 with both players rated at least 2400.

We froze the classifier and thresholds before scoring the [independent PGN](validation/unseen.pgn). Of 12,823 plies, either detector flagged 55 distinct moves. We checked those moves against Chess.com Game Review. The [paired grades](validation/unseen.csv) use 1 for Brilliant and 0 for a different grade. A hit requires the exact game and ply. A false positive is a detector award with a zero review grade. We cannot estimate false negatives from unflagged moves. Multiple games per player and multiple calls per game also limit the effective sample size.

Two earlier 150-game samples informed changes. In [development A](validation/development1.csv) the first rule produced 11 false positives against seven for production. In [development B](validation/development2.csv) the revised rule produced four against two. The linked files show the final rule, which recorded six and three respectively. We exclude both samples from the independent headline figures. The [450-game check](validation/summary.json) measures optimization equivalence only.

## Size and timing

The [weight manifest](validation/weights.json) records compressed and raw bytes and SHA-256 after decompression. Lossless inference packing preserves split thresholds and leaf outputs while omitting unused branch statistics. Six supporting forests retained about 2.14 MB of Python allocations in arrays versus 16.41 MB expanded. This excludes the final CatBoost model, both engines and the rest of the process.

In the [paired benchmark](validation/paired.jsonl), frozen denotes the previous optimized one-worker implementation and fast the compact two-worker implementation. Separate warm processes alternated order over the first 25 independent games on an Apple silicon Mac. Subtract shared_seconds from wall for each game, using zero for a missing field. The resulting means were 0.744 and 0.454 seconds. Standalone means including the shared searches were 0.796 and 0.508 seconds. Both requested 20,364,000 native search nodes across the sample. Overlapping search durations cannot be added to estimate elapsed time. The extra-time estimate assumes the app already has compatible depth-12 results. It excludes cold start and does not measure battery use or device performance.
