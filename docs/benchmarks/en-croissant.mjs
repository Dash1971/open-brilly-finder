// SPDX-License-Identifier: AGPL-3.0-only
// Adapter for the repository's pinned GPL-3.0 scoring and material references.
import { readFileSync } from "node:fs";
import { getAnnotation } from "./ec-score.ts";
import { annotation, isSacrifice } from "./noSweatClassify.ts";

const score = line => line.mate != null
  ? { type: "mate", value: line.mate }
  : { type: "cp", value: line.cp ?? 0 };

const decisions = JSON.parse(readFileSync(0, "utf8")).map(row => {
  const { fen, after, uci, lines, reply } = row;
  const color = fen.split(" ")[1] === "w" ? "white" : "black";
  // Only equality with the played move matters. Both sides use archived UCI.
  const choices = lines.map(line => ({ score: { value: score(line) }, sanMoves: line.moves }));
  const badge = offered =>
    getAnnotation(null, score(lines[0]), score(reply), color, choices, offered, uci) === "!!";
  // A Brilliant requires a sacrifice. Skip the material search if even true cannot earn it.
  const offered = badge(true) && isSacrifice(fen, after);
  const brilliant = badge(offered);
  const port = annotation(undefined, { lines }, reply, color, uci, offered) === "!!";
  if (brilliant !== port) throw new Error("Scoring disagreement on " + fen);
  return Number(brilliant);
});
process.stdout.write(JSON.stringify(decisions));
