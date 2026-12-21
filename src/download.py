"""Download and extract the Zippto Night Owl dataset into data/raw/."""
from __future__ import annotations

import hashlib
from pathlib import Path
import urllib.request
import zipfile

DATA_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/"
    "1797833337810-zippto_night_owl_v1.1.zip"
)
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
ZIP_PATH = RAW_DIR / "zippto_night_owl_v1.zip"

EXPECTED_FILES = [
    "orders.csv",
    "customers.csv",
    "experiment_assignment.csv",
    "stores.csv",
    "riders.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
]


def has_all_raw_files(raw_dir: Path = RAW_DIR) -> bool:
    return all((raw_dir / f).exists() and (raw_dir / f).stat().st_size > 0 for f in EXPECTED_FILES)


def download_and_extract(force: bool = False, raw_dir: Path = RAW_DIR) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    if has_all_raw_files(raw_dir) and not force:
        print(f"All {len(EXPECTED_FILES)} raw files already exist in {raw_dir}. Skipping download.")
        return

    zip_path = raw_dir / "zippto_night_owl_v1.zip"
    print(f"Downloading {DATA_URL} -> {zip_path} ...")
    urllib.request.urlretrieve(DATA_URL, zip_path)
    sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()[:16]
    print(f"Downloaded ({zip_path.stat().st_size:,} bytes, sha256={sha}...)")

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(raw_dir)
    zip_path.unlink(missing_ok=True)

    missing = [f for f in EXPECTED_FILES if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing expected files after extract: {missing}")
    print(f"Extracted {len(EXPECTED_FILES)} files into {raw_dir}.")


if __name__ == "__main__":
    download_and_extract()
