"""Prepare Mute Chess's SF19 small-network UCI subprocess. Usage: python3 setup.py /path/to/open-brilly-finder"""

import hashlib
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = "archive/research/brilliants-prospective-v7-2026-11-03/sources/native-assets"
HASHES = {
    "sf_19_smallnet.js": "114751d6f0c1e98dfedb9eb1928ac86fb763bab2b5282f24e2d7865156abac2e",
    "sf_19_smallnet.wasm": "7e6629d0e1226a0d20c9c2c71c69dd3dccbe260a25f0053d3e5e4e5acea77fbc",
    "nn-61e7af4bb97d.nnue": "61e7af4bb97d51eeeb25d322916f86513b5cd3a827ce189c98c6e31946f99e5b",
}


def main(root):
    here = Path(__file__).resolve().parent
    for name, digest in HASHES.items():
        source = root / BASE / name
        if (here / name).is_file() and hashlib.sha256((here / name).read_bytes()).hexdigest() == digest:
            continue
        if source.is_file():
            data = source.read_bytes()
        elif not (root / ".git").exists():
            url = "https://raw.githubusercontent.com/Dash1971/open-brilly-finder/3cd6ac20a1d79de5aaf4b48fd96f7bb94e6bfdba/"
            with urllib.request.urlopen(url + BASE + "/" + name, timeout=60) as response:
                data = response.read()
        else:
            data = subprocess.check_output(["git", "-C", str(root), "show", f"HEAD:{BASE}/{name}"])
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected SHA-256 for {source}")
        dest = here / name
        if not dest.exists() or dest.read_bytes() != data:
            dest.write_bytes(data)
    binary = here / "sf19"
    binary.chmod(binary.stat().st_mode | 0o100)
    print(f"Ready for UCI under Node.js 24: {binary}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
