"""Pick 100 random AI-labelled training messages for a person to check in Label Studio.

Usage:  python scripts/make_check_sample.py   -> annotation/train/check_100.json
The AI's highlights and verdict are pre-filled; the checker corrects them.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sta.text import script_of  # noqa: E402

D = Path(__file__).resolve().parents[1] / "annotation" / "train"
rows = [json.loads(x) for x in (D / "train_ai_labels.jsonl").read_text("utf-8").splitlines()]
tasks = []
for r in random.Random(2026).sample(rows, 100):
    result = [{"from_name": k, "to_name": "text", "type": "choices", "value": {"choices": [v]}}
              for k, v in (("verdict", r["verdict"]), ("language", r["language"]), ("script", script_of(r["text"])))]
    result += [{"id": f"{r['id']}-{i}", "from_name": "tactic", "to_name": "text", "type": "labels",
                "value": {"start": s["start"], "end": s["end"], "text": s["text"], "labels": [s["tactic"]]}}
               for i, s in enumerate(r["spans"])]
    tasks.append({"data": {"text": r["text"], "pilot_id": r["id"]}, "predictions": [{"model_version": "prefill", "result": result}]})
(D / "check_100.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=1), "utf-8")
print(len(tasks), "messages,", sum(len(t["predictions"][0]["result"]) - 3 for t in tasks), "highlights")
