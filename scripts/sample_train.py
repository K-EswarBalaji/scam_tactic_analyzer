"""Draw 1,000 English + Hinglish training messages for AI labelling.

Usage:  python scripts/sample_train.py     -> annotation/train/train_messages.csv

Nothing here repeats or nearly repeats a pilot/test message, and real Hinglish
messages are left out because they are saved for the test set.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sample_pilot as sp  # noqa: E402

OUT = sp.ROOT / "annotation" / "train"


def q(lang, src, labels, extra=None):
    def cond(p):
        m = (p.language == lang) & (p.source == src) & p.label.isin(labels)
        if lang == "hinglish":
            m &= p.origin != "real"
        return m & extra(p) if extra else m
    return cond


S, B, P = ["scam"], ["benign"], ["spam"]
STRATA = [
    (90, q("hinglish", "ridham_synth", S)), (130, q("hinglish", "kaggle_indiascam9", S)),
    (80, q("hinglish", "pjbrav_hinglish", P)), (40, q("hinglish", "sid_scamshield", S, lambda p: p.origin == "synthetic")),
    (90, q("hinglish", "ridham_synth", B)), (40, q("hinglish", "pjbrav_hinglish", B)),
    (40, q("hinglish", "kaggle_indiascam9", B + P)),
    (30, q("en", "imc25_smishing", S, lambda p: p.scam_type.isin(["hey mum/dad", "wrong number"]))),
    (40, lambda p: (p.language == "en") & (p.label == "scam") & p.source.isin(["rasheq_scamshield", "kaggle_india_social_fraud", "kaggle_indiascam9"])
        & p.text.str.contains(sp.SECRECY_RX, case=False)),
    (160, q("en", "imc25_smishing", S, lambda p: p.country == "IND")),
    (60, q("en", "kaggle_india_social_fraud", S)), (40, q("en", "kaggle_indiascam9", S)),
    (60, q("en", "kaggle_india_social_fraud", B)), (60, q("en", "scam_ham_india", P)),
    (40, q("en", "scam_ham_india", B, lambda p: ~p.text.str.contains(sp.STOCKS_RX, case=False))),
]


def main():
    pilot = pd.read_csv(sp.OUT / "pilot_key_DO_NOT_SHARE.csv")
    pool = pd.read_parquet(sp.POOL)
    bad = {ln.split("#")[0].strip() for ln in sp.EXCLUDE_FILE.read_text("utf-8").splitlines()}
    pool = pool[pool.language.isin(["en", "hinglish"]) & ~pool.uid.isin(bad | set(pilot.uid))]
    pool = pool[sp.usable(pool)].copy()
    taken = [set(sp.dedup_key(t).split()) for t in pilot.text]
    idx, short = [], []
    for k, (n, cond) in enumerate(STRATA):
        c = pool[cond(pool)]
        while n:                                   # take as many as the near-copy rule allows
            before = len(taken)
            try:
                idx += sp.pick(c, n, taken)
                break
            except SystemExit:
                short.append((k, n)); del taken[before:]; n -= 1
    t = pool.loc[idx].copy()
    t["text"] = t.text.map(sp.mask).str.replace("\n", " ", regex=False)
    t = t.drop_duplicates("text").sample(frac=1, random_state=sp.SEED).reset_index(drop=True)
    t.insert(0, "train_id", [f"T{i:04d}" for i in range(1, len(t) + 1)])
    assert not set(t.dup_group) & set(pilot.dup_group)
    OUT.mkdir(parents=True, exist_ok=True)
    t[["train_id", "text", "language", "script", "origin", "source", "uid", "dup_group", "licence", "redistributable"]].to_csv(
        OUT / "train_messages.csv", index=False, encoding="utf-8-sig")
    print(len(t), t.language.value_counts().to_dict(), t.source.value_counts().to_dict(), {k: min(m for j, m in short if j == k) - 1 for k in {j for j, _ in short}})


if __name__ == "__main__":
    main()
