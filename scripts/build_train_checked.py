"""Training labels with the user's checked 100 messages replacing the AI's.

Usage:  python scripts/build_train_checked.py   -> annotation/train/train_checked.jsonl
Reads   annotation/exports/train100_checked.csv  (Tactics column: "TACTIC: phrase / phrase | ..." or "none";
        "..." inside a phrase splits it into two phrases)
"""
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_ai_labels import CODE, parse_spans  # noqa: E402

LETTER = {v: k for k, v in CODE.items()}
V = dict(scam="s", promotional="p", benign="b", unsure="u")


def main():
    rows = [json.loads(x) for x in (ROOT / "annotation/train/train_ai_labels.jsonl").read_text("utf-8").splitlines()]
    ai = {r["id"]: r for r in rows}
    h = pd.read_csv(ROOT / "annotation/exports/train100_checked.csv").set_index("ID")
    errors, changed = [], Counter()
    for tid, c in h.iterrows():
        r = ai[tid]
        code = ""
        if c.Tactics.strip() != "none":
            for part in c.Tactics.split(" | "):
                t, ph = part.split(": ", 1)
                code += f"|{LETTER[t]}:" + ";".join(p.strip() for x in ph.split(" / ") for p in x.split("...") if p.strip())
        spans = parse_spans(tid, V[c.Verdict], code, r["text"], errors)
        tactics = [t for t in CODE.values() if any(s["tactic"] == t for s in spans)]
        changed["verdict"] += c.Verdict != r["verdict"]
        changed["tactics"] += set(tactics) != set(r["tactics"])
        ai[tid] = {**r, "verdict": c.Verdict, "language": c.Language, "tactics": tactics, "spans": spans,
                   "label_source": "checked by the user", "confidence": c.Confidence}
    # T1001-T1150 (extra genuine) and T2001-T2435 (Tamil/Telugu-English): the user checked all of them on
    # 2026-12-26; their 11 + 30 corrections were written straight into ai_labels/batch05-07.txt
    for tid, r in ai.items():
        if 1001 <= int(tid[1:]) <= 1150 or 2001 <= int(tid[1:]) <= 2435:
            r["label_source"] = "ai draft, checked by the user"
    if errors:
        sys.exit("\n".join(errors))
    out = ROOT / "annotation/train/train_checked.jsonl"
    out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ai.values()), "utf-8")
    # zero-shot setting: the same data without Tamil-English and Telugu-English
    zs = [x for x in ai.values() if x["language"] not in ("ta_en", "te_en")]
    (ROOT / "annotation/train/train_checked_no_tate.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in zs), "utf-8")
    print(f"{len(ai)} training messages ({len(h)} checked) -> {out}  |  {len(zs)} without ta_en/te_en")
    print("by language:", dict(Counter(x["language"] for x in ai.values())))
    print(f"of the {len(h)} checked: verdict changed {changed['verdict']}, tactic set changed {changed['tactics']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
