"""Turn annotation/ai_labels/pilot.txt into AI labels for the 200 test (pilot) messages.

Usage:  python scripts/build_pilot_ai_labels.py            (AI draft)
        python scripts/build_pilot_ai_labels.py --checked  (after the person's fixes -> test200_gold.jsonl)
Writes  annotation/pilot/pilot_ai_labels.jsonl   (one record per message)
        annotation/pilot/check_test_200.json      (Label Studio tasks with the AI labels pre-filled)
The user asked for AI labels here because they label alone; every one is to be checked by a person
in Label Studio, and the report must say the test labels are AI-drafted and human-checked.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from build_ai_labels import VERDICT, parse_spans  # noqa: E402
from sta.text import script_of  # noqa: E402

D = Path(__file__).resolve().parents[1] / "annotation"
FILES = {"pilot_core_150": None, "pilot_tamil_25": "ta_en", "pilot_telugu_25": "te_en"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checked", action="store_true")
    checked = ap.parse_args().checked
    tasks = {}
    for f, lang in FILES.items():
        for t in json.loads((D / "pilot" / f"{f}.json").read_text("utf-8")):
            pre = {r["from_name"]: r["value"]["choices"][0] for r in t["predictions"][0]["result"]}
            tasks[t["data"]["pilot_id"]] = (t["data"]["text"], lang or pre["language"])
    out, errors = {}, []
    for line in filter(None, (D / ("ai_labels/pilot_checked.txt" if checked else "ai_labels/pilot.txt")).read_text("utf-8").splitlines()):
        m = re.fullmatch(r"(P\d{3}) ([spbu])((?:\|[A-Z]:[^|]+)*)", line)
        if not m or m[1] in out or m[1] not in tasks:
            errors.append(f"bad or repeated line: {line}")
            continue
        text, lang = tasks[m[1]]
        spans = parse_spans(m[1], m[2], m[3], text, errors)
        out[m[1]] = dict(id=m[1], text=text, language=lang, verdict=VERDICT[m[2]],
                         tactics=sorted({s["tactic"] for s in spans}), spans=spans,
                         label_source="ai draft (claude-opus-5-5), checked by the user" if checked else "ai:claude-opus-5-5, to be human-checked")
    errors += [f"{pid}: no label" for pid in tasks if pid not in out]
    if errors:
        sys.exit("\n".join(errors))
    (D / ("pilot/test200_gold.jsonl" if checked else "pilot/pilot_ai_labels.jsonl")).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out.values()), "utf-8")
    if checked:
        return summary(out)
    ls = []
    for r in out.values():
        result = [{"from_name": k, "to_name": "text", "type": "choices", "value": {"choices": [v]}}
                  for k, v in (("verdict", r["verdict"]), ("language", r["language"]), ("script", script_of(r["text"])))]
        result += [{"id": f"{r['id']}-{i}", "from_name": "tactic", "to_name": "text", "type": "labels",
                    "value": {"start": s["start"], "end": s["end"], "text": s["text"], "labels": [s["tactic"]]}}
                   for i, s in enumerate(r["spans"])]
        ls.append({"data": {"text": r["text"], "pilot_id": r["id"]}, "predictions": [{"model_version": "prefill", "result": result}]})
    (D / "pilot/check_test_200.json").write_text(json.dumps(ls, ensure_ascii=False, indent=1), "utf-8")
    summary(out)


def summary(out):
    print(len(out), "messages,", sum(len(r["spans"]) for r in out.values()), "highlights")
    print(dict(Counter(r["verdict"] for r in out.values())), dict(Counter(r["language"] for r in out.values())))
    print(dict(Counter(t for r in out.values() for t in r["tactics"]).most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
