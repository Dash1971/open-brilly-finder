# Testing Mute Exchange v9 in Mobile Maia and Mute Chess

**Proposed integration. Both apps still use Mute Exchange v8.** Mute Exchange v9 needs additional searches, feature extraction and a CatBoost evaluator. Replacing the production JSON alone will fail. Keep production results visible while evaluating the candidate separately on completed games.

[Study report](REPORT.md) · [Reference and tests](README.md) · [Exact scoring protocol](METHODS.md#scoring-protocol)

## Shared contract

1. Feed a completed standard game, starting position, ordered UCI moves, ratings and side selection into a cancellable background job. Retain repetition history. Use one-based plies for output. For study parity, score only movers rated at least 2400. The opponent may have any rating. Keep production handling for unrated or lower-rated movers. Applying the same master standard at all ratings would be a separate product decision and requires testing.
2. Extract offers and same-player history using [the reference](runtime/brilliant-master-v19/evidence19.py). Preserve capture and promotion values, en passant, move legality and consecutive same-color offers. Never read subsequent game moves as evidence. Use the same mover perspective, mate conversion, centipawn conventions and principal variations as each reference path.
3. Schedule native searches as specified in [search.py](runtime/brilliant-master-v7/search.py). Start with one worker. Key each reusable result by engine build, network, options, full position including history where applicable, ordered allowed moves, MultiPV and budget. Clear at the end of a game and on cancellation. A timed app search can end before depth 12. Check the actual settings and completed depth before reusing it. Changing the network, search depth, node budget or move order requires a fresh comparison.
4. Read the [seven assets](validation/weights.json) under runtime. Verify each SHA-256 after gzip decompression. The final [CatBoost classifier](runtime/brilliant-master-v19/forest.cbm.gz) takes 423 ordered numeric inputs. Preserve float32 input semantics, the positive-class score, the exact tree comparisons and the [policy](runtime/brilliant-master-v19/policy19.json). The six supporting forests use OBF1 or OBF2. See the [Python decoder](runtime/brilliant-master-v11/pack.py) and [JavaScript decoder](runtime/brilliant-master-v11/unpack.mjs). The JavaScript decoder handles OBF bytes only. It does not run the final CatBoost model or implement the full detector.
5. Port the [supporting decision](runtime/brilliant-master-v18/master18.py) and [dependency selection](runtime/brilliant-master-v19/master19.py). The supporting decision is internal. Substituting the production badge for it changes results. Preserve any earlier offer that can affect a later decision. Return the ply, UCI move, final score and award separately. A skipped candidate, a valid rejection and an engine failure should be distinguishable.
6. On cancellation, missing evidence or asset failure, discard unfinished candidate results and retain the production review. Key any candidate cache by model hash and analysis profile. Avoid rewriting stored production reviews when a user reopens a game.

## Mobile Maia

The current Dart path is [MoveClassifier in review_widgets.dart](https://github.com/Dash1971/maia-chess-android/blob/3e5635948874b6620ae0070b87c31e229d2484aa/lib/src/review_widgets.dart#L325) and [BrilliantExchange in brilliant_exchange.dart](https://github.com/Dash1971/maia-chess-android/blob/3e5635948874b6620ae0070b87c31e229d2484aa/lib/src/brilliant_exchange.dart). See the [existing classification contract](https://github.com/Dash1971/maia-chess-android/blob/3e5635948874b6620ae0070b87c31e229d2484aa/docs/OPEN_BRILLY_FINDER_27.md).

- Add an opt-in candidate evaluator alongside the existing classification job. Give it the whole move sequence and engine evidence. Keep engine work outside the UI isolate and propagate cancellation and game changes to every search.
- Compare a Dart tree evaluator or a native library accessed through FFI against the Python outputs. Load the final forest once per worker and load supporting assets on demand. Test Android memory pressure before considering a second engine.
- Compare raw detector output first, then apply the app's existing move precedence, excluded plies and confirmation rules separately. Verify saved reviews, reopening, graph labels, PGN export with and without annotations and cancellation during the second search.
- Start with the existing [parity tests](https://github.com/Dash1971/maia-chess-android/blob/3e5635948874b6620ae0070b87c31e229d2484aa/test/brilliant_exchange_parity_test.dart). Keep those production expectations intact and create separate Mute Exchange v9 fixtures.

## Mute Chess

The production classifier lives in the [Lila fork’s noSweatClassify.ts](https://github.com/Dash1971/lila/blob/de0768a6573751e32ade1f230b32840f9346dac1/ui/analyse/src/noSweatClassify.ts#L102). It calls [evaluateBrilliantExchange](https://github.com/Dash1971/lila/blob/de0768a6573751e32ade1f230b32840f9346dac1/ui/analyse/src/noSweatBrilliantExchange.ts) synchronously. The [move-mark guide](https://github.com/Dash1971/mute-chess/blob/28119dfe608b80dc36c5ee3ca2d873548bfae179/docs/brilliant-moves.md) describes the review settings and display rules.

- Compute the candidate in a Web Worker linked to the [full review](https://github.com/Dash1971/lila/blob/de0768a6573751e32ade1f230b32840f9346dac1/ui/analyse/src/noSweatFullReview.ts). Pass a completed map of decisions by ply to the classifier. Keep the synchronous move renderer free of engine searches.
- Serve versioned weights from the same origin. Account for automatic HTTP decompression before unpacking. Test an exported tree evaluator or WebAssembly implementation for exact score parity. The current browser engine and the study’s fixed-budget native engine can produce different lines.
- Keep the existing production source ID and its saved annotations intact. Give experimental results a separate source ID. Preserve book precedence, other glyphs, accuracy and centipawn loss. Check Fast, Balanced and Thorough separately, including incomplete iterations and a tab closed mid-review.

## Decision before rollout

| Test | Evidence to collect |
| --- | --- |
| Port parity | Match [31 example rows](validation/live.csv), [439 independent candidates](validation/unseen-scores.csv) and the gallery decisions. Compare unrounded scores and require identical awards on the same evidence. Check both sides of 0.60 and 0.85. |
| Engine parity | Replay [the recorded requests](validation/engine-results.json.gz), then run actual app engines on the same games. Separate differences in evidence from differences in scoring or UI policy. |
| Accuracy | Freeze the port before sampling new master players. Review the union of both detectors’ calls. Report hits and false positives per app and review mode. Use fully labeled games when estimating recall. |
| Resource cost | Compare time to first and final results, median and slow-game latency, peak memory, battery, heat and cancellation on representative phones and browsers. Include cold starts and long games. |
| Rollback | Disable the experiment and confirm that newly computed and saved production reviews behave exactly as before. |

Switch the default only after further independent testing shows a useful gain without increased false positives and the device costs are acceptable. The desktop results alone cannot settle that decision.
