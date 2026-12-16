# Mute Exchange v9 research data

Use the files here to look up moves, reconstruct training inputs and inspect the development history. The [research report](../../studies/master-19/REPORT.md) and [methods](../../studies/master-19/METHODS.md) explain the published comparison with Mute Exchange v8. The [original Game Review table](../../studies/brilliant-exchange-2026-11-22/data/chesscom-review-moves.csv.gz) stays separate because the later collections recorded different information.

The original research name was **Master 19**. The archive, file paths and `master19_*` columns retain that name. The `production` column refers to v8.

## Find a move

Join on `game_id` and `ply`. Ply 1 is White's first move. The PGN Link header ends with the game ID. The CSVs include standard algebraic notation (SAN) and coordinate notation (UCI). Each move row has a mover rating of at least 2400. The PGNs retain both sides for context.

### Gallery accounts

[Account totals](gallery-accounts.csv) · [3,413 labeled moves](gallery-labels.csv) · [124,660 moves](gallery-moves.csv.gz) · [2,989 games](gallery-games.pgn.gz)

The move table covers the gallery player's side. A 1 in `gallery_brilliant` means the saved gallery listed the move. Zero means it was absent. **A gallery omission alone cannot establish a false positive.**

| Group | Accounts | Games | Moves | Listed Brilliants |
| --- | ---: | ---: | ---: | ---: |
| dev | 11 | 1,707 | 70,735 | 1,961 |
| cal | 5 | 341 | 14,596 | 379 |
| test | 7 | 941 | 39,329 | 1,073 |

The seven test galleries were reused during development. The final Mute Exchange v9 results here cover that group only. The other groups have blank final predictions. The `candidate_kind` field records the saved sacrifice classification where available. The `excluded_id` flag marks membership in the [training exclusion list](../../studies/master-19/training/excluded.json). A gallery row can be outside the training matrix for other reasons, such as failing the offer filter.

### Sampled games

[Game list](sample-games.csv) · [43,846 moves](sample-moves.csv.gz) · [498 games](sample-games.pgn.gz)

Both sides were scored in these games. The 48 earlier control games have production results only in this table. The two development samples and the independent sample each contain 150 games. Keep their purposes separate.

| Sample | Games | Moves | Moves in games with a saved badge check |
| --- | ---: | ---: | ---: |
| control | 48 | 4,525 | 4,525 |
| development-a | 150 | 13,489 | 2,786 |
| development-b | 150 | 13,009 | 2,289 |
| independent | 150 | 12,823 | 3,560 |

For `review_source=sequence` (87 games) we checked the saved move-sequence checksum and Brilliant locations against the PGN. For `zero` (63 games) the record says there were no Brilliants and has no sequence checksum. In both groups `review_brilliant` is 1 for a recorded Brilliant and 0 otherwise. For `unchecked` (348 games) it is blank. A blank badge list in the game file needs the same source check.

**These are binary badge observations.** Full Chess.com move classes and evaluations were not collected for this entire sample. Checks concentrated on games with model awards. Some saved lists include other Brilliants in those games. Use the [paired comparison](../../studies/master-19/README.md) for hits and false positives on flagged moves. These checks cannot measure recall over all sampled moves.

### Reading the predictions

- `production` is the Mute Exchange v8 decision. The gallery's `supporting_award` records the historical supporting detector.
- `master19_score` is the final classifier score where evaluated. `master19_award` includes the decision rules. Zero means no award. A blank means the result is unavailable for that field.
- The [published training rows](../../studies/master-19/training/features.csv.gz) include earlier archives and selected development candidates. Their `source` field distinguishes review labels from gallery membership.

## Rebuild from a full checkout

Use Python 3.12 from the repository root. The first command verifies all 10,829 logical files without extracting them. The second writes a new directory and also recreates 17 historical ZIP packages. Allow at least 5 GB of free space. Omit `--packages` if you only want the research files.

```sh
python3.12 data/master-19/restore.py
python3.12 data/master-19/restore.py ../master-19-restored --packages
```

The restore uses only the standard library. For a partial copy use a new destination and one or more options such as `--prefix work/nineteen/`. The next steps require the full restore. After installing the [study dependencies](../../studies/master-19/requirements.txt), run the following from the repository root.

```sh
python3.12 -m venv .venv/master19
.venv/master19/bin/python -m pip install -r studies/master-19/requirements.txt
.venv/master19/bin/python data/master-19/build_tables.py ../master-19-restored ../new-tables
.venv/master19/bin/python data/master-19/rebuild_training.py ../master-19-restored --out ../rebuilt.csv.gz
```

[build_tables.py](build_tables.py) parses the games and cross-checks saved moves, badges and decisions. It writes the seven CSV and PGN files to a new directory. Compare decompressed content if gzip versions differ. [rebuild_training.py](rebuild_training.py) reconstructs same-player context from JSON evidence, applies exclusions, recovers ratings and sources and checks the order, six metadata fields and all 423 float32 features against the published 12,592 rows. The optional output must be a new path. Follow the [training and replay guide](../../studies/master-19/README.md) to refit the classifier and reproduce the reported results.

## Development archive

[File inventory](archive/files.csv) · [Historical package contents](archive/packages.csv) · [Checksums](SHA256SUMS)

The file inventory maps each historical path to a member of one of 34 compressed archives or a file already stored in this Git revision. Identical content is stored once. Use a complete checkout of the same commit. The inventory gives original and published SHA-256 hashes, published size in bytes, transformation and executable flag. The ZIP index preserves 7,031 member paths and content hashes. Restored ZIP timestamps and container hashes can differ.

| Restored path under work/ | Contents |
| --- | --- |
| large/labels, large/gallery, large/months | Captured gallery keys, matched games, per-player predictions and public game pools |
| headtohead, large, confirm, final19 | Control, development and independent draws, games and saved review evidence |
| expanded, blind*, controls | Earlier training inputs and validation runs, including blind18/all-moves.csv.gz |
| nineteen | Split, exclusions, candidate inventory, archive and gallery JSONL evidence, calibration, model fits, policy and replay |
| compact | Engine traces, full and optimized decisions, parity checks, timing and packaging work |
| repo/studies/brilliant-master-v*, Brilly-* | Historical implementations and experiment snapshots |

The restored `outputs/` directory contains historical reports and comparison tables. These files document the work as it happened. Some scripts assume the original directory layout or older software. Use the commands above for the supported rebuild. Historical pickle files are preserved for provenance. Loading a pickle can execute code. None of the steps above needs to load one.

Of the 10,829 paths, 10,173 retain their original bytes. We reduced 531 public game snapshots to selected fields for rated standard chess with at least one player rated 2400 or above, kept only public username and title fields in 120 profile records and made local paths portable in five files. The public pools include games that were never selected. Browser state, credentials, installed dependencies and unrelated scratch files are outside this archive.
