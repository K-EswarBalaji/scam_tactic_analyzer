"""Zip what the GPU notebook needs into kaggle/sta_bundle.zip.

Usage:  python scripts/make_kaggle_bundle.py   (run again after the test labels are checked)
Upload the zip to Kaggle as a PRIVATE dataset named "sta-bundle": some source texts may not be shared.
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [*sorted((ROOT / "src/sta").glob("*.py")), ROOT / "scripts/train_tactic_model.py",
         ROOT / "annotation/train/train_checked.jsonl", ROOT / "annotation/train/train_checked_no_tate.jsonl",
         ROOT / "annotation/train/long_train.jsonl",
         ROOT / "annotation/pilot/test200_gold.jsonl", ROOT / "annotation/pilot/long_eval.jsonl"]
out = ROOT / "kaggle/sta_bundle.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in FILES:
        z.write(f, f.relative_to(ROOT).as_posix())
print(len(FILES), "files ->", out)
