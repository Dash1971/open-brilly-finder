# When the sacrifice stays on the board

A study of Mute Exchange v9, the proposed successor to v8 in Mobile Maia and Mute Chess.

[Open Brilly Finder](../../README.md) · [Production study](../brilliant-exchange-2026-11-22/REPORT.md) · [Run Mute Exchange v9](README.md) · [Methods](METHODS.md)

## Abstract

**Mute Exchange v9 recognized 883 of 1,073 Chess.com Brilliants (82.3%) in seven master-level players’ galleries. Mute Exchange v8, the production model in Mobile Maia and Mute Chess, recognized 770 (71.8%) on the same moves.** The gain was 10.5 percentage points. We saw the largest improvement in recognition rate when a piece was still on offer from the player's previous turn.

We had already seen these galleries during development. To check whether the improvement carried over to ordinary games, we froze the detector and tested it on 150 separately drawn blitz games. Version 9 matched four more Brilliant moves and made three fewer false-positive calls. Only 15 moves separated the two detectors in that sample. We need a larger independent test and measurements inside both apps before deciding whether to replace v8.

## One rook, two Brilliants

In [this game](https://www.chess.com/game/live/185799384556), White played **31.Rxh6**. Black could take the rook with the g-pawn. Instead Black moved the queen to c8. White then played **32.Qh5**, leaving the same rook on h6.

| After 31.Rxh6 | After 31...Qc8 32.Qh5 |
| :---: | :---: |
| ![White's rook has just moved from h1 to h6. Black can play gxh6.](figures/ply-61.svg) | ![White's queen has moved from f5 to h5. Black can still play gxh6.](figures/ply-63.svg) |
| Both detectors found this Brilliant. | Only v9 found this Brilliant. |

The arrow shows a possible capture. Chess.com’s gallery gives White a Brilliant for both moves. For the second one, a detector has to consider what changed when the queen moved. A rule that ignores an old offer would miss it. A rule that rewards the same hanging rook every turn would give away too many badges.

## What the model learned

Mute Exchange v8 checks whether the opponent can win at least two pawns’ worth of material by capturing a piece and trading on its square. It uses the position and existing engine lines to decide whether the move deserves a badge.

Mute Exchange v9 also asks what happens if the opponent takes the offer and what happens if they decline. It compares those lines with the player's alternatives before the move. It accounts for material the player just won, checks how much could come back in the next few moves and tracks whether the same piece was in danger on the previous turn.

We trained a forest of 500 decision trees on 12,592 master-level examples. Each tree asks a short series of questions about the position, the possible replies and the preceding play. Their combined score can confirm or reject a supporting classifier’s choice. A new award needs stronger evidence, including a meaningful material loss and no easy alternative above the study’s limit. The detector never sees the opponent's actual next move when scoring.

## Where the gains came from

These 941 games came from the Brilliant galleries of seven players. We counted only the gallery owner’s labeled moves. They were rated at least 2400 when they played them. The opponent could have any rating.

| Type of sacrifice | Gallery moves | v8 found | v9 found | Net gain |
| --- | ---: | ---: | ---: | ---: |
| Direct, the piece just moved | 777 | 604 (77.7%) | 663 (85.3%) | +59 |
| Indirect, another piece is on offer | 228 | 144 (63.2%) | 179 (78.5%) | +35 |
| Continuing, the offer was already there | 66 | 22 (33.3%) | 41 (62.1%) | +19 |
| Outside the common offer test | 2 | 0 | 0 | 0 |
| **Total** | **1,073** | **770 (71.8%)** | **883 (82.3%)** | **+113** |

Direct sacrifices accounted for the most extra hits. Continuing sacrifices saw the biggest change in percentage points, though there were only 66 of them. Version 9 found 137 Brilliants that v8 missed and missed 24 that v8 found. It improved on six of the seven players. The [per-player breakdown](METHODS.md#gallery-results-by-player) shows where it lost ground.

A gallery tells us which known Brilliants we found. A move missing from that gallery could still earn a Brilliant in a fresh review. We therefore used a separate sample to check false positives.

## What happened in ordinary games?

We selected five rated blitz games per sampled account from 30 accounts, without requiring a Brilliant in the game. Both sides were rated at least 2400. We scored all 12,823 individual moves and checked the union of the two detectors’ awards against Chess.com Game Review.

| Independent sample of 150 games | Mute Exchange v8 | Mute Exchange v9 |
| --- | ---: | ---: |
| Awards matching Chess.com | 34 | **38** |
| Awards Chess.com did not give | 13 | **10** |
| Total awards | 47 | 48 |

Both detectors matched 33 Brilliants and shared seven false positives. Of the eight moves only v9 flagged, five were hits and three were false positives. Of the seven only v8 flagged, one was a hit and six were false positives.

The observed difference is encouraging. A few changed decisions could reverse it. We did not label every unflagged move, so we cannot calculate recall from these games or promise a lower false-positive rate for every player. The [original Mute Exchange v8 study](../brilliant-exchange-2026-11-22/REPORT.md) used a different test player and engine evidence. All comparisons here use the same moves within each sample.

## What would it cost in the apps?

The seven model files occupy **1.15 MB compressed** or **1.72 MB decoded**. The production model is a 480 KB JSON file. Engines and libraries are separate. The main cost comes from extra Stockfish searches.

We reuse identical searches within a game and skip supporting decisions that cannot affect an award. On a Mac, the detector took an average of **0.74 seconds per game** beyond shared depth-12 searches in a paired 25-game benchmark. Running two native engines in parallel reduced that to **0.45 seconds** while using substantially more memory. Both configurations requested the same number of nodes. These are warm desktop timings. We have yet to measure phone performance, browser memory or battery use.

**Mute Exchange v8 remains in both apps.** The next test is to run both detectors silently on the same completed reviews, check disagreements on a larger independent sample and measure the cost on real devices. The [integration plan](INTEGRATION.md) describes how to do that without changing users’ existing reviews.

[Reproduce the results](README.md) · [Study design and limits](METHODS.md) · [Labeled gallery moves](validation/gallery.csv) · [Independent review labels](validation/unseen.csv)

Board diagrams use the pieces by Colin M. L. Burnett and contributors distributed with python-chess. See the [piece license](../../archive/research/brilliants-improvement-2026-11-03/visuals/assets/CBURNETT-GPL2-LICENSE) and [drawing script](validation/figure.py). This project is independent of Chess.com.
