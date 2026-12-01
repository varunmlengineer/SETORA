"""Download the public lending dataset used to train the Setora risk model.

Source: H2O.ai's ``loan.csv`` (github.com/h2oai/app-consumer-loan), a cleaned
extract of LendingClub's public loan statistics with a binary ``bad_loan``
outcome column. The file is fetched once and its SHA-256 is checked so that
everybody on the team trains on exactly the same bytes.

Usage:  python ml/download_data.py
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/h2oai/app-consumer-loan/master/data/loan.csv"
SHA256 = "ba16b5e37be7aff0063fa68e606a9ae27d12a7be2b6b0171b6bb37a5bece0260"
DEST = Path(__file__).resolve().parent / "data" / "raw" / "loan.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if not DEST.exists():
        print(f"Downloading {URL}")
        urllib.request.urlretrieve(URL, DEST)  # noqa: S310 - fixed https URL
    actual = sha256(DEST)
    if actual != SHA256:
        print(f"Checksum mismatch for {DEST}\n  expected {SHA256}\n  actual   {actual}")
        return 1
    print(f"OK  {DEST}  ({DEST.stat().st_size:,} bytes, sha256 verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
