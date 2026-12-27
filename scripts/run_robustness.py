"""Robustness: how much do scores drop when the test messages are written differently?

Each test message is changed in one way (typos, SMS short forms, emoji, ...) and every system is
scored again. Labels stay the same, because the meaning does not change. Only tactic macro-F1 and
scam-F1 are scored: the changes move characters, so evidence-phrase positions no longer line up.
  python scripts/run_robustness.py          (XLM-R on CPU takes a few minutes)
Writes results/robustness.md and results/robustness.json.
"""
import json
import random
import re
import sys
from pathlib import Path

import torch
from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
from run_baselines import keyword, per_tactic  # noqa: E402
from sta.evaluate import report  # noqa: E402
from train_tactic_model import TacticModel, predict  # noqa: E402

SHORT = {"you": "u", "your": "ur", "are": "r", "please": "pls", "account": "a/c", "message": "msg", "number": "no.",
         "today": "2day", "for": "4", "to": "2", "hai": "h", "nahi": "nhi", "kar": "kr", "karo": "kro", "kya": "kya",
         "mein": "me", "aap": "ap", "bhai": "bro", "thanks": "thx", "amount": "amt", "immediately": "immd"}
URL = re.compile(r"<URL>|https?://\S+|www\.\S+|\b[\w-]+\.(?:com|in|net|org|xyz|site|co)(?:/\S*)?")


def typos(text, rng):
    # swap two inner letters in ~15% of longer words, like fast thumb typing
    def f(m):
        w = m.group()
        if len(w) > 3 and rng.random() < 0.15:
            i = rng.randrange(1, len(w) - 2)
            w = w[:i] + w[i + 1] + w[i] + w[i + 2:]
        return w
    return re.sub(r"[A-Za-z]+", f, text)


def sms_speak(text, rng):
    return re.sub(r"[A-Za-z]+", lambda m: SHORT.get(m.group().lower(), m.group()), text)


def emoji(text, rng):
    marks = ["🔥", "🎉", "⚠️", "✅", "🙏", "💰"]
    return " ".join(w + (" " + rng.choice(marks) if rng.random() < 0.2 else "") for w in text.split(" "))


PERTURB = {
    "clean": lambda t, r: t,
    "lowercase": lambda t, r: t.lower(),
    "UPPERCASE": lambda t, r: t.upper(),
    "typos (15% of words)": typos,
    "no punctuation": lambda t, r: re.sub(r"[.,!?:;'\"()]", "", t),
    "SMS short forms": sms_speak,
    "emoji added": emoji,
    "link -> bit.ly": lambda t, r: URL.sub(lambda m: "bit.ly/" + "".join(r.choice("abcdefXYZ0123456789") for _ in range(6)), t),
}


def selfcheck():
    rng = random.Random(0)
    assert sms_speak("Please verify your account", rng) == "pls verify ur a/c"
    assert "bit.ly/" in PERTURB["link -> bit.ly"]("go to http://sbi-kyc.in now", rng)
    assert len(typos("verification required immediately", rng)) == len("verification required immediately")


def main():
    selfcheck()
    gold = [json.loads(x) for x in (ROOT / "annotation/pilot/test200_gold.jsonl").read_text("utf-8").splitlines()]
    d = ROOT / "results/model_xlmr-all"
    info = json.loads((d / "info.json").read_text("utf-8"))
    tok = AutoTokenizer.from_pretrained(d)
    model = TacticModel(info["base"])
    model.load_state_dict(torch.load(d / "weights.pt", map_location="cpu"))
    recs = []
    for name, fn in PERTURB.items():
        rng = random.Random(0)
        recs += [dict(r, id=(name, r["id"]), text=fn(r["text"], rng)) for r in gold]
    recs.sort(key=lambda r: len(r["text"]))   # similar lengths per batch = little padding, much faster on CPU
    texts = [(r["id"], r["text"]) for r in recs]
    preds = {"XLM-R": predict(model, tok, recs, info["max_len"], "cpu"), "TF-IDF": per_tactic(texts), "keyword": keyword(texts)}
    scores = {}
    for name in PERTURB:
        scores[name] = {s: {k: report(gold, [dict(x, id=x["id"][1]) for x in p if x["id"][0] == name])["all"][k]
                            for k in ("macro_f1", "scam_f1")} for s, p in preds.items()}
        print(name, {s: round(100 * v["macro_f1"], 1) for s, v in scores[name].items()}, flush=True)
    (ROOT / "results/robustness.json").write_text(json.dumps(scores, indent=1), "utf-8")

    systems = list(scores["clean"])
    md = ["# Robustness: scores on changed test messages (200 messages)\n",
          "Tactic macro-F1, with the change from the clean score in brackets. Scam F1 is in robustness.json.\n",
          "| Change | " + " | ".join(systems) + " |", "|---" * (len(systems) + 1) + "|"]
    for name, row in scores.items():
        cells = []
        for s in systems:
            v, base = 100 * row[s]["macro_f1"], 100 * scores["clean"][s]["macro_f1"]
            cells.append(f"{v:.1f}" if name == "clean" else f"{v:.1f} ({v - base:+.1f})")
        md.append(f"| {name} | " + " | ".join(cells) + " |")
    md.append("\nThe keyword lists were written after seeing the test set, so their clean score is too high.")
    md.append("\nXLM-R is the demo model (results/model_xlmr-all, seed 1). Mostly-capital messages are read in lower case (unshout); "
              "before that fix, the run 2 model scored 59.5 on UPPERCASE.")
    (ROOT / "results/robustness.md").write_text("\n".join(md) + "\n", "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
