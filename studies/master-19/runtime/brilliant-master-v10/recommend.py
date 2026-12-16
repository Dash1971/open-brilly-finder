#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Gate entire follow-up rules on the historical Game Review audit only.

Run without arguments in results/ to build approved-rules.json. Pass that file
to filter the local reviewer's CSV on standard input. Never reads reserved reviews.
"""

import csv
import json
import sys
from pathlib import Path

ROUTES = {"renewed", "sustained", "delayed return"}


def audit():
    with open("current-check10.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    if len({(r["game_id"], r["ply"]) for r in rows}) != 51 or len(rows) != 51:
        raise ValueError("Incomplete historical review")
    if {r["reason10"] for r in rows} != ROUTES or not all(
        r["current_brilliant"] in ("0", "1") and r["move_match"] == "1" for r in rows
    ):
        raise ValueError("Missing or unsupported review data")
    allowed = sorted(ROUTES - {r["reason10"] for r in rows if r["current_brilliant"] == "0"})
    print("Recommended additions", allowed)
    Path("approved-rules.json").write_text(json.dumps(allowed, indent=2) + "\n")


def gate(row, allowed):
    if not set(allowed) <= ROUTES:
        raise ValueError("Unknown rule")
    if row["reason"] in ROUTES and row["reason"] not in allowed:
        return {**row, "reason": "base", "brilliant": row["base_brilliant"]}
    return row


def apply(allowed, source, destination):
    if not set(allowed) <= ROUTES:
        raise ValueError("Unknown rule")
    reader = csv.DictReader(source)
    if not {"reason", "brilliant", "base_brilliant"} <= set(reader.fieldnames or []):
        raise ValueError("Expected reviewer output")
    writer = csv.DictWriter(destination, reader.fieldnames)
    writer.writeheader()
    for row in reader:
        writer.writerow(gate(row, allowed))
