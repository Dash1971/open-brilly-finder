# SPDX-License-Identifier: AGPL-3.0-only
"""Pack or recover a V10 tree model without quantizing any inference fields."""

import argparse
import gzip
import json
import struct
from collections import Counter
from array import array
import sys
from pathlib import Path

HEADER = struct.Struct("<4sBIIII")
NUMBER = struct.Struct("<d")
FIELDS = ("f", "t", "l", "r", "v", "leaf")


def pack(model, full=False):
    """By default elide unused internal node values. full=True preserves these too."""
    splits = Counter()
    tokens = []
    weights = bytearray()

    def add(t):
        if set(t) != set(FIELDS) or len({len(t[k]) for k in FIELDS}) != 1:
            raise ValueError("Unknown tree schema")

        def visit(i):
            is_leaf = t["leaf"][i]
            if is_leaf not in (0, 1):
                raise ValueError("Invalid leaf bit")
            if full or is_leaf:
                weights.extend(NUMBER.pack(t["v"][i]))
            if is_leaf:
                if any(t[k][i] for k in ("f", "t", "l", "r")):
                    raise ValueError("Nonzero placeholders")
                tokens.append(None)
                return i + 1
            pair = (t["f"][i], NUMBER.pack(t["t"][i]))
            splits[pair] += 1
            tokens.append(pair)
            if t["l"][i] != i + 1 or visit(i + 1) != t["r"][i]:
                raise ValueError("Expected preorder tree")
            return visit(t["r"][i])

        if visit(0) != len(t["leaf"]):
            raise ValueError("Unreachable nodes")

    def strip(x):
        if isinstance(x, dict):
            if "$trees" in x:
                raise ValueError("Reserved name")
            return {k: strip(v) for k, v in x.items()}
        if isinstance(x, list):
            if x and isinstance(x[0], dict) and "leaf" in x[0]:
                for tree in x:
                    add(tree)
                return {"$trees": len(x)}
            return [strip(v) for v in x]
        return x

    meta = json.dumps(strip(model), separators=(",", ":"), allow_nan=False).encode()
    codes = {pair: i for i, (pair, _) in enumerate(splits.most_common(), 1)}
    if len(codes) > 32767:
        raise ValueError("Too many unique splits")
    numbers = b"".join(t for f, t in codes) + weights
    stream = bytearray()
    for pair in tokens:
        code = codes.get(pair, 0)
        if code >= 128:
            stream.append(128 + (code >> 8))
        stream.append(code & 255)
    # Store like-significance bytes together to improve ordinary gzip transport.
    # Larger models address more than 256 features. Preserve OBF1 for old readers.
    wide = any(f > 255 for f, _ in codes)
    ids = b"".join(struct.pack("<H", f) for f, _ in codes) if wide else bytes(f for f, _ in codes)
    head = HEADER.pack(
        b"OBF2" if wide else b"OBF1",
        int(full),
        len(meta),
        len(codes),
        len(stream),
        len(numbers) // 8,
    )
    return head + meta + ids + stream + b"".join(numbers[i::8] for i in range(8))


class PackedForest:
    """Preorder nodes. Left children are adjacent. A leaf's link indexes its weight."""

    __slots__ = ("roots", "codes", "links", "features", "numbers")

    def __init__(self, features, numbers):
        self.roots = array("I")
        self.codes = array("H")
        self.links = array("I")
        self.features = features
        self.numbers = numbers

    def accumulate(self, raw, values):
        codes, links = self.codes, self.links
        features, numbers = self.features, self.numbers
        for i in self.roots:
            while code := codes[i]:
                j = code - 1
                i = i + 1 if values[features[j]] <= numbers[j] else links[i]
            raw += numbers[links[i]]
        return raw


def unpack(blob, *, compact=False):
    magic, full, size, ns, length, count = HEADER.unpack_from(blob)
    pos = HEADER.size
    width = 2 if magic == b"OBF2" else 1
    if (
        magic not in (b"OBF1", b"OBF2")
        or full > 1
        or ns > min(count, 32767)
        or pos + size + width * ns + length + 8 * count != len(blob)
    ):
        raise ValueError("Invalid header or length")
    meta = json.loads(blob[pos : pos + size])
    pos += size
    features = struct.unpack_from(f"<{ns}H", blob, pos) if width == 2 else blob[pos : pos + ns]
    pos += ns * width
    end = pos + length
    numbers = bytearray(8 * count)
    for i in range(8):
        numbers[i::8] = blob[end + i * count : end + (i + 1) * count]
    next_value = ns
    if compact:
        floats = array("d")
        floats.frombytes(numbers)
        if sys.byteorder != "little":
            floats.byteswap()
        if width == 2:
            features = array("H", features)

    def token():
        nonlocal pos
        if pos >= end:
            raise ValueError("Incomplete tree")
        code = blob[pos]
        pos += 1
        if code >= 128:
            if pos >= end:
                raise ValueError("Incomplete split")
            code = ((code & 127) << 8) | blob[pos]
            pos += 1
        if code > ns:
            raise ValueError("Invalid split")
        return code

    def read_forest(size):
        forest = PackedForest(features, floats)

        def node():
            nonlocal next_value
            i = len(forest.codes)
            code = token()
            forest.codes.append(code)
            forest.links.append(next_value)
            next_value += int(full or not code)
            if code:
                node()
                forest.links[i] = len(forest.codes)
                node()

        for _ in range(size):
            forest.roots.append(len(forest.codes))
            node()
        return forest

    def read_tree():
        t = {k: [] for k in FIELDS}

        def node():
            nonlocal next_value
            i = len(t["leaf"])
            code = token()
            t["leaf"].append(int(not code))
            t["f"].append(features[code - 1] if code else 0)
            t["t"].append(NUMBER.unpack_from(numbers, 8 * (code - 1))[0] if code else 0.0)
            t["v"].append(
                NUMBER.unpack_from(numbers, 8 * next_value)[0] if full or not code else 0.0
            )
            next_value += int(full or not code)
            t["l"].append(0)
            t["r"].append(0)
            if code:
                t["l"][i] = node()
                t["r"][i] = node()
            return i

        node()
        return t

    def restore(x):
        if isinstance(x, dict):
            if "$trees" in x:
                if compact:
                    return read_forest(x["$trees"])
                return [read_tree() for _ in range(x["$trees"])]
            return {k: restore(v) for k, v in x.items()}
        if isinstance(x, list):
            return [restore(v) for v in x]
        return x

    model = restore(meta)
    if pos != end or next_value != count:
        raise ValueError("Trailing data")
    return model


def read_asset(path):
    """Decode only when needed. Raw assets take precedence in a source checkout."""
    if path.is_file():
        return path.read_bytes()
    return gzip.decompress(path.with_name(path.name + ".gz").read_bytes())


def load_weights(path):
    """Prefer inference weights in compact builds. Older source trees ship JSON."""
    binary = path.with_suffix(".obf")
    if binary.is_file() or binary.with_name(binary.name + ".gz").is_file():
        return unpack(read_asset(binary), compact=True)
    return json.loads(path.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--full", action="store_true", help="Also retain unused branch weights")
    parser.add_argument("--unpack", action="store_true")
    args = parser.parse_args()
    data = args.source.read_bytes()
    if args.unpack:
        args.output.write_text(json.dumps(unpack(data), separators=(",", ":"), allow_nan=False))
    else:
        packed = pack(json.loads(data), args.full)
        args.output.write_bytes(packed)
        for name, item in [("source", data), ("packed", packed)]:
            print(
                name,
                "raw",
                len(item),
                "gzip -9",
                len(gzip.compress(item, compresslevel=9, mtime=0)),
            )
