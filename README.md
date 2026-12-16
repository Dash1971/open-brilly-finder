# Open Brilly Finder

**Open Brilly Finder studies how to recognize the sacrifices that earn a Brilliant (!!) on Chess.com.** Mobile Maia and Mute Chess use Mute Exchange. We also publish a separate candidate for master-level games.

| Model | Status | Research and code |
| --- | --- | --- |
| **Mute Exchange** | Current production model in both apps | [Illustrated report](studies/brilliant-exchange-2026-11-22/REPORT.md) · [Model and implementation](studies/brilliant-exchange-2026-11-22/README.md) |
| **Master 19** | Research candidate for moves by players rated 2400 or higher | [Illustrated report](studies/master-19/REPORT.md) · [Model and reproduction](studies/master-19/README.md) · [Integration plan](studies/master-19/INTEGRATION.md) |

[Research datasets](data/README.md) · [Master 19 moves and development archive](data/master-19/README.md) · [Rebuild the published models](docs/REPRODUCIBILITY.md)

## Master 19 · Research candidate

What if a player offers a rook, the opponent declines, and the next move leaves the rook on offer? [See an example from a master game](studies/master-19/REPORT.md#one-rook-two-brilliants).

On the **same 1,073 gallery Brilliants** from seven players, Master 19 recognized **883 (82.3%)** and Mute Exchange recognized **770 (71.8%)**. In a separate sample of 150 rated blitz games, Master 19 recorded **38 matches and 10 false positives** against **34 and 13** for Mute Exchange. The gallery was reused during development. The independent sample is small.

Master 19 is a possible replacement that needs further testing and integration work. Both apps still use Mute Exchange. The original production study below used different games and engine settings.

## Mute Exchange · Production model

We collected Chess.com Game Reviews for more than a thousand games and built a classifier that tests for a real piece offer, then uses a small trained model to decide which offers earn a badge.

### Results at a glance

![Mute Exchange finds 300 of 416 Brilliants against 259 for Mute Selective, with 19 and 15 badges outside the gallery.](studies/brilliant-exchange-2026-11-22/figures/results.png)

In **337 Witty_Alien games held out from training**, Mute Exchange recognized **300 of 416 Chess.com Brilliants (72.1%)**. It awarded 319 badges; **300 matched Chess.com's gallery (94.0%)**. Our previous classifier, Mute Selective, recognized 259 (62.3%) in the same games.

Of the 19 badges outside the gallery, 7 are Brilliants when Chess.com reviews those games today.

Both classifiers were scored on Mute Chess's own Stockfish 19 Fast review output for these games. This is a measured result for one titled player's games, not a promise for every player or setting.

**[Read the Mute Exchange research report →](studies/brilliant-exchange-2026-11-22/REPORT.md)**

### How it works

First, a chess test: after the move, can the opponent capture a knight, bishop, rook or queen and come out at least two points ahead on that square? That covers 8,290 of the 8,295 Brilliants we collected.

Then a model trained on **33,037 labeled moves** scores the offer. It looks at what happens if the piece is taken, whether the offer was already standing, what the opponent just did, and what Stockfish thinks of the move.

The model is a set of small decision trees. It runs **locally in the browser as ordinary JavaScript**. Training happens ahead of time; it does not learn during play or call a remote service. The code and trained weights are open.

### What we learned about Chess.com's badge

- A Brilliant is always the move Chess.com's engine liked best. Nearly best never counts.
- It always offers a piece, and almost never leaves the mover worse off.
- A piece moved into danger that cannot be won straight back is Brilliant 93% of the time. A piece merely left hanging behind a bigger threat almost never is.
- Chess.com's engine and Stockfish often prefer different moves. That, more than anything, limits how closely an open classifier can follow.

### Get the data and code

- **[Chess.com review labels for 77,696 moves](studies/brilliant-exchange-2026-11-22/data/chesscom-review-moves.csv.gz)**: class, evaluation and preferred move
- **[Annotated PGN](https://raw.githubusercontent.com/Dash1971/open-brilly-finder/main/studies/brilliant-selective-2026-11-06/data/seven-accounts-last-12-months-chesscom-brilliants.pgn)**: 7,019 games and 8,298 gallery Brilliants across seven accounts
- [Trained model, browser code and Python reference](studies/brilliant-exchange-2026-11-22/README.md)
- [Methods, test boundaries and limits](studies/brilliant-exchange-2026-11-22/METHODS.md)
- [Complete research evidence](docs/RESEARCH-INDEX.md)

## What comes next

Test Master 19 with more independent players and each app’s own review settings. Measure the extra analysis time, memory and battery use on devices before deciding whether to switch. [See the integration plan for both apps](studies/master-19/INTEGRATION.md).

App releases are managed separately in [Mobile Maia](https://github.com/Dash1971/maia-chess-android) and [Mute Chess](https://github.com/Dash1971/mute-chess).

## Credits

We build on and credit [En Croissant](https://github.com/franciscoBSalgueiro/en-croissant), [WintrChess](https://github.com/WintrCat/wintrchess-lib), [Knight's Eye](https://github.com/knights-eye-chess/move-classifier) and the other projects in our [comparison notes](studies/brilliant-selective-2026-11-06/COMPARISONS.md). This project is independent of Chess.com and those projects; Chess.com's full classification formula is private.

[License](LICENSE) · [Third-party attribution](THIRD_PARTY.md) · [Mute Chess Research](https://github.com/Dash1971/mute-chess-research). Research and documentation used OpenAI Codex and Anthropic Claude assistance.
