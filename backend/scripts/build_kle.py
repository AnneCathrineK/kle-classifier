"""Download the KLE XML once and turn it into JSONL files the app can load.

Run from backend/:
    python -m scripts.build_kle            # download if missing, then parse
    python -m scripts.build_kle --refresh  # download again, e.g. after a new KLE release

The public API is only called when a raw file is missing or --refresh is given.
"""

import argparse
import json
import urllib.request
from dataclasses import asdict
from pathlib import Path

from app.core.config import (
    BACKEND_DIR,
    EMNEPLAN_FILE,
    HANDLINGSFACETTER_FILE,
    RAW_DIR,
)
from app.kle.parser import parse_emneplan, parse_handlingsfacetter

API_URL = "https://api.kle-online.dk/resources/kle"


def download(name: str, refresh: bool) -> Path:
    path = RAW_DIR / f"{name}.xml"
    if path.exists() and not refresh:
        print(f"Using existing {path.relative_to(BACKEND_DIR)}")
        return path

    print(f"Downloading {API_URL}/{name} ...")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        f"{API_URL}/{name}", headers={"User-Agent": "kle-classifier"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    # Write to a temp file first so an interrupted download never leaves a half file behind.
    tmp = path.with_suffix(".xml.tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return path


def write_jsonl(items: list, path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(asdict(item), ensure_ascii=False) + "\n")
    print(f"Wrote {len(items)} entries to {path.relative_to(BACKEND_DIR)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="download the XML again")
    args = parser.parse_args()

    entries = parse_emneplan(download("emneplan", args.refresh))
    facets = parse_handlingsfacetter(download("handlingsfacetter", args.refresh))

    write_jsonl(entries, EMNEPLAN_FILE)
    write_jsonl(facets, HANDLINGSFACETTER_FILE)


if __name__ == "__main__":
    main()
