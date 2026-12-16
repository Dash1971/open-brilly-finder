# Rebuild the published models

A full checkout contains the training inputs needed to refit the selected classifiers. Use Python 3.12 and run the commands below from the repository root. Once the dependencies are installed, the refits work offline without a Chess.com account or a local research directory.

| Model | Published starting point | Check performed |
| --- | --- | --- |
| [Mute Exchange v8](../studies/brilliant-exchange-2026-11-22/README.md) | 33,037 training rows in the [candidate table](../studies/brilliant-exchange-2026-11-22/data/candidates.csv.gz) | Recomputed the cutoff and 222 trees. Exact JSON match |
| [Mute Selective](../studies/brilliant-selective-2026-11-06/README.md) | 6,293 cases and recipe r009 in the [scientific archives](../studies/brilliant-selective-2026-11-06/SOURCE-MANIFEST.json) | Refit 128 trees. Exact JSON match |
| Experimental forest | 3,724 cases with saved feature windows | Refit 64 trees. Exact JSON match |
| Original forest | 848 cases with saved feature windows | Refit 64 trees. Exact JSON match |
| [Mute Exchange v9](../studies/master-19/README.md) | 12,592 ordered rows with 423 features | Rebuilt the table from saved evidence. Refit 500 trees and matched predictions with six supporting models held fixed |

We tested the older fits in fresh virtual environments using data from Git commit `cfb7e6e9639efec5aba51de7599ea04d37017b2a` and the refit scripts below. The scripts train the models before comparing their output with the archived weights. They fail on a difference. Byte equality describes our test on Apple silicon. Different math libraries or platforms may change floating-point results.

## Check published results without training

```sh
python3.12 studies/brilliant-exchange-2026-11-22/reproduce.py
python3.12 studies/brilliant-selective-2026-11-06/reproduce.py
python3.12 tools/reproduce_results.py --verify-forest
```

These use saved evidence. See the [offline tools](../tools/README.md) for individual decisions. A successful recount alone cannot show that a new fit produces the same trees.

## Refit Mute Exchange v8

```sh
python3.12 -m venv .venv/exchange
.venv/exchange/bin/python -m pip install -r tools/requirements-190.txt
.venv/exchange/bin/python tools/refit_exchange.py
```

The [refit script](../tools/refit_exchange.py) replaces the need for intermediate review caches in the original research workflow. The CSV rounded six columns to six significant digits. The script recovers five win-chance values or differences from centipawn scores and the safe alternative fraction from legal move counts. It checks that rounding again gives the published values. It preserves training order, groups five validation folds by game and selects the highest recall at precision of at least 0.953. The resulting cutoff is 0.8193002847777424.

Use scikit-learn **1.9.0** here. In our test, 1.7.2 and 1.8.0 each stopped at 201 trees. The production export has 222.

## Refit Selective and the earlier forests

```sh
python3.12 -m venv .venv/earlier
.venv/earlier/bin/python -m pip install -r tools/requirements-172.txt
.venv/earlier/bin/python tools/refit_selective.py
.venv/earlier/bin/python tools/refit_legacy.py
```

[Selective](../tools/refit_selective.py) uses scikit-learn **1.7.2** and reads the selected recipe, feature names and numerical inputs directly from the archived files. It checks their hashes. [The other two fits](../tools/refit_legacy.py) use NumPy and the archived training windows. The Exchange v8 and Selective commands accept `--out path.json` to save a matching model to a new file.

| Export | Expected SHA-256 |
| --- | --- |
| Mute Exchange v8 | `992a792a646b11e612486c4fe26796fc38ee47f395f2220b00d26db65ba1e27d` |
| Mute Selective | `1a7150fbe52f440922d94d3ae2af337383d63f370b52d0379aeee22d581d056c` |
| Experimental | `e153a3d151a8803d13fc85ba857c9297541a5d45b627f776ea56f1a249002332` |
| Original | `44704ac06378d3f671a4eed959e21959f759c0437c71af1f9119d1081293c0b7` |

## Rebuild Mute Exchange v9

Start with the [move tables and development archive](../data/master-19/README.md) to regenerate the training matrix. The [study instructions](../studies/master-19/README.md) cover fitting the final classifier, replaying both methods and running live engines. CatBoost records metadata that can vary across fits, so the check compares probabilities with absolute tolerance 1e-12.

## Limits

These checks reproduce the selected fits from saved inputs. They do not rerun every exploratory search, regenerate every engine evaluation from PGN or collect fresh proprietary grades. Chess.com can change a label over time. For the precise scope of each dataset see the [data guide](DATA.md).
