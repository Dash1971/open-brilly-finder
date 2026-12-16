# Open Brilly Finder

**When does a sacrifice deserve a Brilliant (!!) badge?** We study how Chess.com answers that question and build open classifiers for [Mobile Maia](https://github.com/Dash1971/maia-chess-android) and [Mute Chess](https://github.com/Dash1971/mute-chess). Both apps use **Mute Exchange v8**, and we’re evaluating **v9** as its successor.

## Why we started with En Croissant

We love [En Croissant](https://github.com/franciscoBSalgueiro/en-croissant)’s move classification system. Its rules connect engine evaluations to ideas a chess player can recognize, like finding the one strong move in a difficult position. We still use those rules for other move classifications in both apps.

For Brilliants, we wanted to get closer to the moves Chess.com recognizes. We consider Chess.com a leader in move classification, and its Brilliant model is one of the most interesting we’ve seen. A player can earn a Brilliant by leaving a piece hanging, even after the opponent has already declined the sacrifice. Could an open classifier recognize more of those same ideas?

### En Croissant and Mute Exchange v8

En Croissant’s Brilliant rule looks for a sacrifice where the player chose the engine’s top move and it stands well above the next choice. Mute Exchange v8 checks whether the opponent can win material by taking a piece. A model trained on **33,037 moves** then weighs the offer, the preceding moves and Stockfish’s analysis. In Mute Chess, it runs locally in the browser.

We replayed both classifiers on **10,651 moves by Witty_Alien in 337 games** held out of v8 training. Both received the same Stockfish 19 Fast analysis. The benchmark measures how closely each rule matches Chess.com’s Brilliant labels. En Croissant has its own definition of a Brilliant.

![Of 416 gallery Brilliants, En Croissant found 98 and v8 found 300. Against Game Review, En Croissant had 99 hits and 21 false positives. V8 had 304 hits and 15 false positives.](docs/benchmarks/en-croissant-v8.svg)

The chart uses two snapshots of Chess.com’s labels. The **gallery** lists the moves that had earned a Brilliant when we collected it. A later **Game Review** can change the label. We count a hit when that review agrees with an award and a false positive when it doesn’t. We had a review grade for every move in this comparison.

[Benchmark methods and move-by-move results](docs/benchmarks/README.md) · [Original v8 study](studies/brilliant-exchange-2026-11-22/REPORT.md) · [v8 model and code](studies/brilliant-exchange-2026-11-22/README.md)

## What we learned about Chess.com's badge

Across seven accounts in the original study, **8,290 of 8,295** gallery Brilliants let the opponent capture a piece and come out at least two pawns ahead in the exchange on that square. About one move in eight passed that test. What made a particular offer special?

- **The engines can disagree.** In the [original review study](studies/brilliant-exchange-2026-11-22/REPORT.md#3-it-must-be-chesscoms-top-move), all 1,189 Brilliants that passed our offer test were Chess.com’s first choice. In the 337-game benchmark, Stockfish ranked a different move first on 171 of 439 Game Review Brilliants. V8 still found 73 of those 171.
- **A declined sacrifice can earn a second Brilliant.** In [this game](studies/master-19/REPORT.md#one-rook-two-brilliants), White offered a rook with **31.Rxh6**. Black declined with **31...Qc8**. White played **32.Qh5**, leaving the rook on h6. Chess.com gave White a Brilliant for both moves. V8 found the first. V9 found both.
- **The follow-up can be the first move to earn the badge.** Of 66 continuing sacrifices in the v9 test galleries, only 20 followed another Brilliant by the same player. On those 20 follow-ups, v8 found 10 and v9 found 18. In the other 46 cases, the earlier move was absent from the gallery. That’s why v9 tracks the offer even if it didn’t award the earlier move.
- **The piece on offer can stay put.** In 228 of the 1,073 gallery Brilliants, the player moved one piece and offered another. V9 found 179 of these indirect sacrifices, up from 144 for v8.

## Mute Exchange v8 and v9

Both versions learned from master-level play. V9 asks Stockfish to analyze accepting and declining the sacrifice separately. It also tracks what changed since the player’s previous turn.

![V8 found 770 of 1,073 gallery Brilliants and v9 found 883. In 150 independent games, v8 recorded 34 hits and 13 false positives, while v9 recorded 38 hits and 10 false positives.](docs/benchmarks/v8-v9.svg)

Across seven players’ galleries, v9 found **113 more Brilliants** on balance, a gain of **10.5 percentage points**. Direct sacrifices accounted for the largest number of extra hits, with 59. Continuing sacrifices showed the biggest improvement in recognition, from 22 of 66 to 41 of 66. We used these galleries during development.

We then froze v9 and drew **150 independent blitz games** from 30 more players. We checked every move flagged by either version against Game Review. V9 recorded **four more hits and three fewer false positives**. The sample is small, and we can’t estimate how many Brilliants both models missed in those games.

[v9 research report](studies/master-19/REPORT.md) · [v9 model and reproduction](studies/master-19/README.md) · [Move tables and development archive](data/master-19/README.md)

## Research and credits

[Mute Chess Research](https://github.com/Dash1971/mute-chess-research) · [All datasets](data/README.md) · [Rebuild the models](docs/REPRODUCIBILITY.md) · [Research index](docs/RESEARCH-INDEX.md) · [License](LICENSE) · [Third-party credits](THIRD_PARTY.md)

We’re grateful to the developers of [En Croissant](https://github.com/franciscoBSalgueiro/en-croissant), [WintrChess](https://github.com/WintrCat/wintrchess-lib), [Knight’s Eye](https://github.com/knights-eye-chess/move-classifier) and the other projects in our [comparison notes](docs/benchmarks/README.md#sources). This project is independent of Chess.com. Its full classification formula is private. Our research and documentation used OpenAI Codex and Anthropic Claude assistance.

## What comes next

We’ll [test v9 inside Mobile Maia and Mute Chess](studies/master-19/INTEGRATION.md) while keeping v8’s results visible. We’ll compare both versions on fresh master games using each app’s review settings, check disagreements against Game Review and measure analysis time, memory and battery use on real devices. V8 stays in production until we can confirm a useful gain without increasing false positives and show that the extra searches are practical in both apps.
