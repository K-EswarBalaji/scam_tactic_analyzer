"""Turn annotation/ai_labels/batch*.txt into annotation/train/train_ai_labels.jsonl.

Batch line:  <number> <verdict>|<tactic letter>:<phrase>;<phrase>|...
Verdicts  s scam, p promotional, b benign, u unsure, x drop (wrong language or unreadable)
Labels were written by Claude (Opus 5.5) from the message text alone, following guidelines v0.
Stops if a phrase is not word-for-word in its message, or a line is malformed or repeated.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CODE = dict(U="URGENCY", A="AUTHORITY", R="REWARD", T="THREAT", C="CRED_REQUEST", P="PAYMENT_REQUEST",
            L="LINK_OR_APP", G="TOO_GOOD_OFFER", S="SECRECY", E="EMOTIONAL")
VERDICT = dict(s="scam", p="promotional", b="benign", u="unsure")


def parse_spans(tid, verdict, labels, text, errors):
    """'|U:phrase;phrase|A:...' -> spans; problems are appended to errors."""
    spans = []
    if verdict in "bp" and "|A:" in labels:      # rule: AUTHORITY only when the sender seems to be pretending
        errors.append(f"{tid}: AUTHORITY on a genuine message")
    for part in labels.split("|")[1:]:
        for phrase in part[2:].split(";"):
            # every whole-word occurrence of the phrase counts as evidence
            hits = list(re.finditer(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))
            if not hits or part[0] not in CODE:
                errors.append(f"{tid}: {part[0]} '{phrase}' not in: {text}")
            spans += [dict(start=h.start(), end=h.end(), text=phrase, tactic=CODE.get(part[0])) for h in hits]
    return spans


def main():
    msgs = pd.read_csv(ROOT / "annotation/train/train_messages.csv").set_index("train_id")
    out, errors, dropped = {}, [], set()
    for f in sorted((ROOT / "annotation/ai_labels").glob("batch*.txt")):
        for line in filter(None, f.read_text("utf-8").splitlines()):
            m = re.fullmatch(r"(\d{4}) ([spbux])((?:\|[A-Z]:[^|]+)*)", line)
            if not m or "T" + m[1] in out or "T" + m[1] not in msgs.index:
                errors.append(f"{f.name}: bad or repeated line: {line}")
                continue
            if m[2] == "x":
                dropped.add("T" + m[1])
                continue
            tid, r = "T" + m[1], msgs.loc["T" + m[1]]
            spans = parse_spans(tid, m[2], m[3], r.text, errors)
            out[tid] = dict(id=tid, text=r.text, language=r.language, verdict=VERDICT[m[2]],
                            tactics=[t for t in CODE.values() if any(s["tactic"] == t for s in spans)],
                            spans=spans, label_source="ai:claude-opus-5-5", source=r.source, uid=r.uid,
                            dup_group=int(r.dup_group), redistributable=bool(r.redistributable))
    if errors:
        sys.exit("\n".join(errors))
    path = ROOT / "annotation/train/train_ai_labels.jsonl"
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out.values()), "utf-8")
    print(f"{len(out)} labelled + {len(dropped)} dropped of {len(msgs)} ->", path)
    print(dict(Counter(x["verdict"] for x in out.values())), dict(Counter(t for x in out.values() for t in x["tactics"]).most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
