# SPDX-License-Identifier: AGPL-3.0-only
"""Verify the research archive or restore files in a new directory. Never unpickles data."""

import argparse, collections, csv, hashlib, tarfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "archive"
REPO = ROOT.parents[1]


def safe(root, name):
    if not name or Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name:
        raise ValueError(name)
    p = root / name
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError(name)
    return p


def records(name):
    with (BASE / name).open() as f:
        return list(csv.DictReader(f))


def read_repo(name):
    return safe(REPO, name).read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", type=Path, nargs="?", help="New directory. Omit for verification only."
    )
    parser.add_argument(
        "--prefix", action="append", help="Select path prefixes from files.csv, repeatable"
    )
    parser.add_argument(
        "--packages",
        action="store_true",
        help="Also recreate the historical ZIP contents on a full restore",
    )
    args = parser.parse_args()
    if args.packages and (args.prefix or not args.destination):
        parser.error("Packages require a full restore to a new directory")
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in records("files.csv"):
        if not args.prefix or r["path"].startswith(tuple(args.prefix)):
            groups[r["storage"]][r["member"]].append(r)
    if not groups:
        raise ValueError("No matching files")
    if args.destination:
        args.destination.mkdir(parents=True, exist_ok=False)
    restored = {}
    count = 0

    def consume(rows, data):
        nonlocal count
        h = hashlib.sha256(data).hexdigest()
        for r in rows:
            if h != r["sha256"] or len(data) != int(r["bytes"]):
                raise ValueError(r["path"])
            if args.destination:
                dest = safe(args.destination, r["path"])
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as out:
                    out.write(data)
                if r["executable"] == "1":
                    dest.chmod(0o755)
                restored[h] = dest
            count += 1

    for storage, items in sorted(groups.items()):
        if storage == "repository":
            for name, rows in items.items():
                consume(rows, read_repo(name))
            continue
        with tarfile.open(safe(BASE, storage), "r|xz") as arc:
            for item in arc:
                if not item.isfile():
                    raise ValueError(item.name)
                if item.name not in items:
                    if not args.prefix:
                        raise ValueError(item.name)
                    continue
                consume(items.pop(item.name), arc.extractfile(item).read())
        if items:
            raise ValueError(f"Missing {list(items)[:3]}")
    print("Verified", count, "files")
    if args.packages:
        packages = collections.defaultdict(list)
        for r in records("packages.csv"):
            packages[r["package"]].append(r)
        for package, rows in packages.items():
            path = safe(args.destination / "outputs", package)
            with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
                for r in rows:
                    safe(args.destination, r["path"])
                    zi = zipfile.ZipInfo(r["path"])
                    zi.external_attr = (int(r["mode"]) & 0o777) << 16
                    archive.writestr(
                        zi,
                        restored[r["sha256"]].read_bytes(),
                        compress_type=zipfile.ZIP_DEFLATED,
                        compresslevel=1,
                    )
        print("Rebuilt", len(packages), "ZIP packages. Timestamps and container hashes differ.")


if __name__ == "__main__":
    main()
