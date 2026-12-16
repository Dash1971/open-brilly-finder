# Open Brilly Finder

**When does a sacrifice deserve a Brilliant (!!) badge?** We study how Chess.com answers that question and build open classifiers for [Mobile Maia](https://github.com/Dash1971/maia-chess-android) and [Mute Chess](https://github.com/Dash1971/mute-chess). Both apps use **Mute Exchange v8**, and we’re evaluating **v9** as its successor.

## Why we started with En Croissant

We love [En Croissant](https://github.com/franciscoBSalgueiro/en-croissant)’s move classification system. Its rules connect engine evaluations to ideas a chess player can recognize, like finding the one strong move in a difficult position. We still use those rules for other move classifications in both apps.

For Brilliants, we wanted to get closer to the moves Chess.com recognizes. We consider Chess.com a leader in move classification, and its Brilliant model is one of the most interesting we’ve seen. A player can earn a Brilliant by leaving a piece hanging, even after the opponent has already declined the sacrifice. Could an open classifier recognize more of those same ideas?

### En Croissant and Mute Exchange v8

En Croissant’s Brilliant rule looks for a sacrifice where the player chose the engine’s top move and it stands well above the next choice. Mute Exchange v8 checks whether the opponent can win material by taking a piece. A model trained on **33,037 moves** then weighs the offer, the preceding moves and Stockfish’s analysis. In Mute Chess, it runs locally in the browser.

We replayed both classifiers on **10,651 moves by Witty_Alien in 337 games** held out of v8 training. Both received the same Stockfish 19 Fast analysis. The benchmark measures how closely each rule matches Chess.com’s Brilliant labels. En Croissant has its own definition of a Brilliant.

Both charts use **Chess.com Game Review** as the benchmark. When a classifier awards a Brilliant, we count it as **found** if Game Review agrees and as a **false positive** if it gives the move another grade.

![Chess.com Game Review confirmed 99 Brilliants for En Croissant and 304 for v8. En Croissant had 21 false positives and v8 had 15.](docs/benchmarks/en-croissant-v8.svg)

Game Review marked 439 of these moves Brilliant. En Croissant found **99 of 439 (22.6%)** and v8 found **304 of 439 (69.2%)**.

[Benchmark methods and move-by-move results](docs/benchmarks/README.md) · [Original v8 study](studies/brilliant-exchange-2026-11-22/REPORT.md) · [v8 model and code](studies/brilliant-exchange-2026-11-22/README.md)

## What we learned about Chess.com's badge

- **A sacrifice usually puts a piece within reach.** In our [original Game Review study](studies/brilliant-exchange-2026-11-22/REPORT.md#3-it-must-be-chesscoms-top-move), 1,189 of 1,194 Brilliants let the opponent capture a piece and come out at least two pawns ahead in the exchange on that square.
- **The engines can disagree.** All 1,189 of those moves were Chess.com’s first choice. In the 337-game benchmark, Stockfish ranked a different move first on 171 of 439 Brilliants. V8 still found 73 of those 171.
- **A declined sacrifice can earn a second Brilliant.** In [one of the independent games](https://www.chess.com/game/live/186322569138), Black offered a rook with **23...Rxg2+**. White played **24.Kh1**. Black played **24...Bd6**, leaving the rook on g2 for the king to take. Game Review marked both Black moves Brilliant. V8 found the first. V9 found both.
- **The piece on offer can stay put.** In [another game](https://www.chess.com/game/live/187272452492), White played **33.Qf5** and Black took White’s rook with **33...Qxa7**. Game Review gave the queen move a Brilliant. V9 picked up this indirect sacrifice and v8 missed it.

## Mute Exchange v8 and v9

Both versions learned from master-level play. V9 asks Stockfish to analyze accepting and declining the sacrifice separately. It also tracks what changed since the player’s previous turn.

After freezing v9, we tested both versions on **150 independent blitz games** from 30 sampled players. We checked all 55 moves flagged by either version against Game Review.

![In 150 independent games, Game Review confirmed 34 Brilliants for v8 and 38 for v9. V8 had 13 false positives and v9 had 10.](docs/benchmarks/v8-v9.svg)

V9 found **four more Brilliants with three fewer false positives**. The sample is small. Because we checked only flagged moves, we don’t know how many Brilliants both models missed.

[v9 research report](studies/master-19/REPORT.md) · [v9 model and reproduction](studies/master-19/README.md) · [Move tables and development archive](data/master-19/README.md)

## Research and credits

[Mute Chess Research](https://github.com/Dash1971/mute-chess-research) · [All datasets](data/README.md) · [Rebuild the models](docs/REPRODUCIBILITY.md) · [Research index](docs/RESEARCH-INDEX.md) · [License](LICENSE) · [Third-party credits](THIRD_PARTY.md)

We’re grateful to the developers of [En Croissant](https://github.com/franciscoBSalgueiro/en-croissant), [WintrChess](https://github.com/WintrCat/wintrchess-lib), [Knight’s Eye](https://github.com/knights-eye-chess/move-classifier) and the other projects in our [comparison notes](docs/benchmarks/README.md#sources). This project is independent of Chess.com. Its full classification formula is private. Our research and documentation used OpenAI Codex and Anthropic Claude assistance.

## What comes next

We’ll [test v9 inside Mobile Maia and Mute Chess](studies/master-19/INTEGRATION.md) while keeping v8’s results visible. We’ll compare both versions on fresh master games using each app’s review settings, check disagreements against Game Review and measure analysis time, memory and battery use on real devices. V8 stays in production until we can confirm a useful gain without increasing false positives and show that the extra searches are practical in both apps.
