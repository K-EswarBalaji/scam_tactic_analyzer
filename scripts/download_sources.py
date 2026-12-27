"""Download every source in src/sta/sources.py into data/raw/.

Usage:  python scripts/download_sources.py [--force] [--only NAME ...]

Writes data/raw/MANIFEST.json with URL, size, sha256 and download date for
each file, so the dataset build is reproducible and citable.
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta.sources import GH_RAW, HF_PARQUET, SOURCES  # noqa: E402

RAW = ROOT / "data" / "raw"


def fetch(url: str, dest: Path, retries: int = 3) -> None:
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, stream=True, timeout=60) as r:
                r.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                tmp.replace(dest)
            return
        except requests.RequestException as e:
            print(f"    attempt {attempt} failed: {e}")
            if attempt == retries:
                raise
            time.sleep(3 * attempt)


def targets(name: str, src: dict):
    if src["kind"] == "hf":
        configs = src.get("configs", ["default"])
        for config in configs:
            for split in src["splits"]:
                tag = split if config == "default" else f"{config}_{split}"
                yield (HF_PARQUET.format(repo=src["repo"], config=config, split=split),
                       RAW / f"{name}__{tag}.parquet")
    elif src["kind"] == "url":
        yield src["url"], RAW / src["filename"]
    else:
        ext = Path(src["path"]).suffix
        yield GH_RAW.format(repo=src["repo"], path=src["path"]), RAW / f"{name}{ext}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    ap.add_argument("--only", nargs="*", help="source names to download")
    args = ap.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    manifest_path = RAW / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}

    failed = []
    for name, src in SOURCES.items():
        if args.only and name not in args.only:
            continue
        print(f"[{name}] {src['repo']}")
        for url, dest in targets(name, src):
            if dest.exists() and not args.force:
                print(f"  skip (exists) {dest.name}")
                continue
            try:
                fetch(url, dest)
            except Exception:
                failed.append(dest.name)
                continue
            data = dest.read_bytes()
            manifest[dest.name] = {
                "source": name,
                "url": url,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "licence": src["licence"],
                "redistributable": src["redistributable"],
                "downloaded": dt.date.today().isoformat(),
            }
            print(f"  ok   {dest.name} ({len(data) / 1024:.0f} KB)")

    manifest_path.write_text(json.dumps(manifest, indent=2), "utf-8")
    if failed:
        print("FAILED:", ", ".join(failed))
        sys.exit(1)
    print("done ->", RAW)


if __name__ == "__main__":
    main()
