# Learning Chess.com's Brilliant badge from its own Game Review

## Abstract

**Mute Exchange recognizes 72.1% of Chess.com's Brilliant moves in games it never trained on, up from 62.3% for our previous classifier on the same games. 94.0% of the badges it awards match Chess.com's gallery.** Both classifiers were scored on the same engine output: Mute Chess's own Stockfish 19 Fast review.

We got there by changing what we learn from. Earlier work started from another program's idea of a sacrifice and tuned it. This time we started from Chess.com's own Game Review: every move's label, Chess.com's evaluation and Chess.com's preferred move, for 1,005 games. That showed what the badge actually requires, and where an open classifier can and cannot follow.

![Mute Exchange finds 300 of 416 Brilliants against 259 for Mute Selective, with 19 and 15 badges outside the gallery.](figures/results.png)

## What we achieved

We tested on **337 games by Witty_Alien** that were held out from training. Chess.com's Brilliant gallery lists 416 Brilliants in them.

| | Mute Exchange | Mute Selective (previous) |
| --- | ---: | ---: |
| Chess.com Brilliants found | **300 of 416 (72.1%)** | 259 of 416 (62.3%) |
| Badges awarded | 319 | 274 |
| Badges matching the gallery | **300 (94.0%)** | 259 (94.5%) |
| Badges not in the gallery | 19 | 15 |
| ...that Chess.com also rejects when it reviews the game today | 12 | 12 |

The last row matters. The gallery is a snapshot. When Chess.com reviews these same games today it awards 28 Brilliants that are not in the gallery. Seven of Mute Exchange's 19 "wrong" badges are among them.

Both columns come from the same saved Stockfish 19 Fast review output that Mute Chess produced for these games, run through the classifier code that ships in the app. They are a measured result for one titled player's games, not a promise for every player or setting, and not a test in a live browser.

## What Chess.com's review taught us

### 1. The sacrifice test is simple

After the move, can the opponent capture a knight, bishop, rook or queen and come out at least two points ahead on that square?

![Of 262,215 moves, 32,584 pass the offer test, including 8,290 of 8,295 Chess.com Brilliants.](figures/offer-test.png)

That one question covers **8,290 of 8,295** Brilliants across seven accounts. Where Chess.com names the piece ("Rook Sacrifice"), the named piece is the one on offer in 3,794 of 3,795 cases. About one move in eight passes, so the real work is deciding which of those are Brilliant.

### 2. The label is a rule, not an opinion

When the same position and move turn up in different games, Chess.com gives the same label 99% of the time (1,574 of 1,590 repeats). So there is something exact to learn.

### 3. It must be Chess.com's top move

We collected Chess.com's review of 1,005 games: 77,696 moves, each with its label, evaluation and preferred move. Among the gallery accounts' moves it awarded 1,194 Brilliants.

- **1,189** of them pass the offer test.
- **All 1,189** were the move Chess.com's engine liked best. Among 1,526 offers that were not its top move, **none** was Brilliant. "Nearly best" does not count.
- **1,187** gave up more material than the move itself captured.
- **None** left the mover worse than −0.17 by Chess.com's evaluation.
- **1,178** were played when the mover was not in check.

### 4. Not every sound sacrifice counts

Those conditions are necessary but not enough. About one in four moves that meet all of them is still not Brilliant. What separates them is the kind of offer:

![Share labelled Brilliant by situation, from 93% when the moved piece is offered and cannot be won back, down to 17% when the mover's own threat is at least as big.](figures/situations.png)

A piece you move into danger and cannot immediately win back is Brilliant 93% of the time. A piece you simply leave hanging while making a bigger threat of your own almost never is.

### 5. An offer goes stale

If a piece was already on offer a move ago and the opponent declined, leaving it there again is much less likely to be Brilliant.

![Share in the gallery falls from 61% on the first move a piece is on offer to 3% after four moves.](figures/stale-offers.png)

### 6. Chess.com's engine is not ours

This is the hard limit. A Brilliant must be Chess.com's top move, but Chess.com's engine and Stockfish often prefer different moves in sharp positions. Searching deeper helps up to a point and then stops.

![Stockfish's top move matches Chess.com's on 59% of Brilliants at depth 8, 67% at depth 12 and 79% at depth 22.](figures/engine-depth.png)

Chess.com's evaluations also run about 1.7 times larger than Stockfish's for the same position. The two agree closely on who is better (correlation 0.97) but not on the number, and not always on the move.

With Chess.com's own numbers, 398 of the 416 gallery Brilliants in our test games meet the conditions in section 3. With Stockfish's numbers, and insisting on Stockfish's top move, only 261 do. A model that weighs the evidence instead of demanding an exact match does better, and that is what we built.

## How Mute Exchange works

1. **Offer test.** If no piece is capturable for a gain of two or more, the move is not a candidate. Nothing else runs.
2. **Board facts.** What is on offer and what the move captured. What the mover can win straight back if the piece is taken. Whether the piece was already on offer. What the opponent's last move did. How much material can be won by captures alone.
3. **Engine evidence.** The two best lines before the move and the best line after it, which Mute Chess's review already has.
4. **A trained model** turns those 91 numbers into a score. Above the cutoff, the move gets the badge.

The model is a set of 400 small decision trees. It is trained ahead of time and runs in the browser as ordinary JavaScript. It does not call a remote service or learn while you play.

It was trained on **33,037 candidate moves, 7,806 of them Brilliant**: the gallery accounts' moves, plus their opponents' moves in the re-reviewed games. Where we had Chess.com's fresh review of a game we used that label; otherwise the gallery's.

![Found versus false badges for each possible cutoff, with the selected cutoff at 300 found and 19 false.](figures/cutoff.png)

We chose the medium cutoff. A stricter one beats the previous classifier on both counts (261 found, 10 false) but leaves 39 Brilliants on the table.

### The same test the previous classifier faced

Mute Selective was trained on six accounts and tested on 1,000 Witty_Alien games it had never seen. We repeated that exactly: a Mute Exchange model trained only on those six accounts, scored on the same 1,000 games with the same Stockfish 19 Fast output.

| 1,000 games, 1,234 gallery Brilliants | Found | Not in gallery |
| --- | ---: | ---: |
| Mute Selective | 774 (62.7%) | 38 |
| Mute Exchange, medium cutoff | 876 (71.0%) | 58 |
| Mute Exchange, held to 38 | 820 (66.5%) | 38 |

At equal false badges it finds 46 more Brilliants. At the medium cutoff it finds 102 more and awards 20 more that are not in the gallery.

### What moved the needle

On the published 1,000-game test, holding every version to the same 38 false badges:

![Brilliants found rises from 774 for Mute Selective to 869 as board facts are added.](figures/ladder.png)

Rebuilding the classifier from scratch with a deeper engine search and a different learner landed on exactly the previous result. The gains came from telling the model what happens when the piece is taken and whether the offer was new, not from more search or a bigger model.

## Two examples

Both are from the project owner's own games on Mute Chess. Chess.com awards Brilliant to both.

| Legal's Mate: 6.Ne5 | Greek Gift: 12...Bxh2+ |
| :---: | :---: |
| <img src="figures/legals-mate.svg" width="320" alt="White plays Ne5, leaving the queen on d1 to the bishop on g4."> | <img src="figures/greek-gift.svg" width="320" alt="Black plays Bxh2+, offering the bishop to the king."> |
| White leaves the queen to the bishop. If it is taken, Bxf7 is mate. | Black gives the bishop on h2 to open the king. |
| Mute Selective: `!` | Mute Selective: `!?` |
| **Mute Exchange: Brilliant** (score 0.92) | **Mute Exchange: missed** (score 0.59, cutoff 0.82) |

The Greek Gift is an honest miss. Black was already a piece ahead. Among the titled players the model learned from, Chess.com rarely awards Brilliant in that situation, yet it awarded this one to a 1500-rated player. Chess.com says it is more generous at lower ratings. Our data cannot teach that, because every account in it is rated 2400 or higher.

## How this compares with other projects

| Project | Approach |
| --- | --- |
| **En Croissant** | Developer-written rules on engine scores and material changes. Our original starting point. |
| **WintrChess** | Rules on hanging pieces, legal exchanges and immediate punishment after acceptance. |
| **Knight's Eye** | Rules on acceptance, recapture and retained compensation. |
| **Mute Selective** | Chess checks for eligibility, then a forest trained on gallery labels. |
| **Mute Exchange** | One offer test, then a model trained on Chess.com's own review labels and board facts about the offer. |

Only Mute Selective and Mute Exchange were measured on these 337 games. Earlier comparisons with the other projects used different samples and settings and are kept in the [research index](../../docs/RESEARCH-INDEX.md).

## Limits

- **Engine.** The model learned from Stockfish 18 research searches and was tested on Mute Chess's saved Stockfish 19 Fast output. It has never seen Stockfish 19 evidence in training, and it has not been tried in a live browser.
- **One kind of player.** Every account is a titled player. Chess.com is more generous to lower-rated players and we have no data on how.
- **Not a clean-room test.** The 337 games were held out of training, but we studied statistics that included this account while designing the features, and other games by the same account are in the training set.
- **Opening theory.** The model can award Brilliant to known opening sacrifices such as the Fried Liver's 6.Nxf7, which Chess.com labels Book. It did not affect the results here; see the [known limitation and recommended rule](README.md#known-limitation-opening-theory).
- **The gallery moves.** In the 1,005 re-reviewed games, 60 of 1,170 gallery Brilliants are not Brilliant in Chess.com's review today, and 84 of today's 1,194 are not in the gallery.

## Future research

- **Lower-rated players.** Collect reviews from accounts rated 1000 to 1800. This is the clearest gap and the one the Greek Gift exposes.
- **Chess.com's engine.** Its top move is the gate, and ours agrees only about four times in five. A cheap way to predict its choice would raise the ceiling for everything else.
- **The last tenth of the rule.** Even with Chess.com's own numbers, about one award in ten remains unexplained.
- **Train on the site's engine.** The test now uses Mute Chess's own engine output; the training data should too.

[Methods and limits](METHODS.md) · [Exact algorithm, data and reproduction](README.md) · [Research index](../../docs/RESEARCH-INDEX.md)
