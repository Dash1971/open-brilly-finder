# Mute Exchange v9

**Research candidate for Mobile Maia and Mute Chess.** Both apps continue to use [Mute Exchange v8](../brilliant-exchange-2026-11-22/README.md). This study provides a Python reference for completed standard games. It scores moves by players rated at least 2400 and imposes no minimum rating on their opponents.

[Illustrated report](REPORT.md) · [Methods and data](METHODS.md) · [App integration plan](INTEGRATION.md) · [Production report](../brilliant-exchange-2026-11-22/REPORT.md)

The research name for v9 was **Master 19**. Existing paths, commands and output fields retain the identifiers `master-19`, `master19` and `brilliant-master-v19` so earlier experiments remain reproducible.

The [development archive](../../data/master-19/README.md) includes move tables, games, saved evidence and historical experiments. Its rebuild script recovers the complete training matrix from the evidence.

## Reproduce the results

Use Python 3.12. From the root of an Open Brilly Finder checkout, run the following commands in a POSIX shell. Keep the production model in its original directory alongside this study. A sparse checkout needs both study directories.

```sh
cd studies/master-19
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python runtime/brilliant-master-v19/test_optimized.py
python reproduce.py
```

After installation, this check runs offline without Stockfish or a Chess.com account. It checks the [file manifest](SHA256SUMS), verifies the decoded weights, recomputes all 2,214 final gallery scores with the saved supporting decisions and replays both detectors on all 150 independent games using [recorded engine results](validation/engine-results.json.gz). Missing requests fail the replay. The gallery production counts come from saved decisions. Use the live gallery command below to regenerate those decisions.

| Check | Mute Exchange v8 | Mute Exchange v9 |
| --- | ---: | ---: |
| Hits among 1,073 gallery moves | 770 | 883 |
| Independent hits | 34 | 38 |
| Independent false positives | 13 | 10 |

Use `python reproduce.py --sample counts` for a quick recount of the saved labels and decisions. The [methods](METHODS.md) explain which questions each sample can answer.

## Refit the final classifier

```sh
python training/train.py rebuilt.cbm
python reproduce.py --model rebuilt.cbm
```

The [training script](training/train.py) takes the [ordered feature table](training/features.csv.gz), checks the split and feature names, fits 500 trees and compares every training prediction with the released model. The second command checks the new fit on the evaluation data. Use a fresh output filename for each run. CatBoost can write different metadata on each fit. The comparison uses predicted probabilities with an absolute tolerance of 1e-12. We measured a maximum difference of zero on Apple silicon with the pinned packages.

The training recipe starts from the exact final training matrix. The six earlier supporting forests are fixed inputs to the decision rule and ship with the study. This command fits the new 423-feature classifier only. See [training sources and exclusions](METHODS.md#training-data) and [all seven weight hashes](validation/weights.json).

## Score a finished game with live engines

Install Stockfish 18 as `stockfish` on PATH and Node.js 24. Continue from this directory. The setup script checks the pinned small-network Stockfish 19 assets against their hashes. It copies them from the repository archive or reads them through Git in a sparse checkout.

```sh
python runtime/brilliant-master-v7/sf19/setup.py ../..
python runtime/brilliant-master-v19/master19.py validation/example.pgn > calls.csv
diff validation/live.csv calls.csv
python runtime/brilliant-master-v19/master19.py validation/unseen.pgn > calls.csv
diff validation/unseen-scores.csv calls.csv
```

Substitute your own PGN with a completed result and numeric WhiteElo or BlackElo headers. Use `--side white` or `--side black` to restrict scoring. Each output row is a qualifying offer. The one-based ply counts individual moves. Use the **brilliant** column for the award. The score column alone cannot decide an award.

The default uses one native worker. Optional `--workers 2` trades memory for shorter waits. Use `--full-first-pass` to run every supporting check while retaining the per-game search cache. A different engine build or search configuration can change results.

## Additional checks

```sh
python validation/measure.py
python validation/figure.py
python validation/benchmark.py
python reproduce.py --live
python reproduce.py --sample gallery
```

- The memory check compares all 172,791 nodes of the six supporting forests with the expanded decoder. The figure script redraws the report example from [the gallery games](validation/gallery.pgn.gz). Both run offline.
- The benchmark alternates one and two workers on 25 games. It checks identical decisions and search budgets and writes `new-timing.jsonl`. The published [paired timings](validation/paired.jsonl) used the previous optimized one-worker runner and the compact two-worker runner. This command uses the compact code on both sides by default. An optional directory argument selects a separate one-worker package.
- The last two commands run both models with live searches on all 150 independent games or 941 gallery games. These are substantially slower than evidence replay. The gallery comparison checks the labeled moves only.

The [runtime](runtime/) contains the scoring dependencies. Start at [master19.py](runtime/brilliant-master-v19/master19.py), [feature extraction](runtime/brilliant-master-v19/evidence19.py), [context](runtime/brilliant-master-v19/context19.py) and [decision thresholds](runtime/brilliant-master-v19/policy19.json). Earlier module names identify dependencies of this one detector.

[AGPL-3.0-only](../../LICENSE) · [Third-party notices](../../THIRD_PARTY.md) · [Back to Open Brilly Finder](../../README.md)
