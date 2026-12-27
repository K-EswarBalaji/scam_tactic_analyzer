"""Long messages (400-1900 characters) for training and for a separate long-message check.

Writes annotation/train/long_train.jsonl  (scam or genuine only, taken from the source's own label: "weak")
       annotation/pilot/long_eval.jsonl   (never trained on; half "dev" to choose a model, half "test" to report)
Kinds in long_eval: genuine; hidden = the same genuine text with one scam from the test set placed inside; long_scam.
sid_scamshield is left out: many of its long texts have the wrong label.
"""
import json
import random
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
rng = random.Random(0)


def shingles(text):
    w = re.sub(r"\d+", "0", text.lower()).split()
    return {" ".join(w[i:i + 5]) for i in range(max(1, len(w) - 4))}


def write(path, rows):
    (ROOT / path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


pool = pd.read_parquet(ROOT / "data/interim/pool.parquet")
pool = pool[pool.label.isin(["benign", "scam"]) & pool.source.isin(["rasheq_scamshield", "scam_ham_india", "scamguardbench", "imc25_smishing", "kaggle_indiascam9"])
            & pool.origin.isin(["real", "synthetic"]) & pool.language.isin(["en", "hinglish"]) & pool.text.str.len().between(400, 1900)]
pool = pool.sample(frac=1, random_state=0).drop_duplicates("dup_group")

groups = {(lab, org): pool[(pool.label == lab) & (pool.origin == org)] for lab in ("benign", "scam") for org in ("real", "synthetic")}
genuine = pd.concat([groups["benign", "real"][:40], groups["benign", "synthetic"][:60]])
long_scam = groups["scam", "real"][:50]
held = [shingles(t) for t in [*genuine.text, *long_scam.text]]


def is_copy(text):
    s = shingles(text)
    return any(len(s & h) > 0.3 * min(len(s), len(h)) for h in held)


gold = [json.loads(x) for x in (ROOT / "annotation/pilot/test200_gold.jsonl").read_text("utf-8").splitlines()]
scams = [r["text"] for r in gold if r["verdict"] == "scam"]
rng.shuffle(scams)
rows = []
for i, (r, s) in enumerate(zip(genuine.itertuples(), scams)):
    split = "dev" if i % 2 else "test"
    w = r.text.split()
    k = rng.randrange(len(w) // 4, len(w))
    rows += [dict(id=f"LG{i}", text=r.text, verdict="benign", kind="genuine", origin=r.origin, split=split),
             dict(id=f"LH{i}", text=" ".join([*w[:k], s, *w[k:]]), verdict="scam", kind="hidden", origin=r.origin, split=split)]
rows += [dict(id=f"LS{i}", text=t, verdict="scam", kind="long_scam", origin="real", split="dev" if i % 2 else "test") for i, t in enumerate(long_scam.text)]
write("annotation/pilot/long_eval.jsonl", rows)

b = pd.concat([groups["benign", "real"][40:], groups["benign", "synthetic"][60:]])
b = b[~b.text.map(is_copy)]
s = pd.concat([groups["scam", "real"][50:350], groups["scam", "synthetic"][:300]])
s = s[~s.text.map(is_copy)].sample(frac=1, random_state=0)[:len(b)]   # as many scams as genuine: long must not mean "safe"
train = [dict(id=u, text=t, verdict=v, weak=True) for u, t, v in zip([*b.uid, *s.uid], [*b.text, *s.text], ["benign"] * len(b) + ["scam"] * len(s))]
write("annotation/train/long_train.jsonl", train)
print("long_eval", len(rows), pd.Series([(r["split"], r["kind"], r["origin"]) for r in rows]).value_counts().to_dict())
print("long_train", len(b), "genuine,", len(s), "scam;", b.origin.value_counts().to_dict(), s.origin.value_counts().to_dict())
