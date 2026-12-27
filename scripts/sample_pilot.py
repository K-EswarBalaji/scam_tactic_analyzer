"""Pick the 200 pilot messages from data/interim/pool.parquet.

Usage:  python scripts/sample_pilot.py

Outputs (annotation/pilot/):
  pilot_core_150.json     English + Hinglish      } Label Studio import files
  pilot_tamil_25.json     Tamil-English           } (only the text, an id and a
  pilot_telugu_25.json    Telugu-English          }  pre-filled language/script)
  pilot_key_DO_NOT_SHARE.csv   source, source label, origin: never show to annotators
  pilot_report.md         counts

The sample is fixed by SEED. Pilot messages must never go in the final test set:
exclude the dup_group values listed in the key file.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta.text import dedup_key, romanized_language  # noqa: E402

POOL = ROOT / "data" / "interim" / "pool.parquet"
OUT = ROOT / "annotation" / "pilot"
SEED = 2026
MAX_JACCARD = 0.5      # two pilot messages may share at most this share of their words

SECRECY_RX = r"(?:do not|don'?t) (?:tell|inform|disconnect|discuss)|keep (?:this|it) (?:a )?(?:secret|confidential)"

# scam_ham_india's "ham" is full of stock-market chatter; keep ordinary messages only
STOCKS_RX = r"stock|share|market|invest|trad|profit|index|nifty|sensex|price|fund|bullish|rise|decline|percent|per cent|%|buy|sell|loss|position|hold|IPO|sector|compan|valuation|quarter|analy|India"

# Messages read by hand and removed (broken text, explicit content, not a message ...).
EXCLUDE_FILE = ROOT / "annotation" / "pilot_exclude.txt"

# (name, group, how many, filter). Order matters: rarest strata are filled first.
STRATA = [
    # --- Hinglish (80)
    ("hi-real", "hinglish", 20, lambda p: (p.language == "hinglish") & (p.origin == "real")),
    ("hi-ridham-scam", "hinglish", 14, lambda p: (p.language == "hinglish") & (p.source == "ridham_synth") & (p.label == "scam")),
    ("hi-indiascam-scam", "hinglish", 16, lambda p: (p.language == "hinglish") & (p.source == "kaggle_indiascam9") & (p.label == "scam")),
    ("hi-pjbrav-spam", "hinglish", 8, lambda p: (p.language == "hinglish") & (p.source == "pjbrav_hinglish") & (p.label == "spam")),
    ("hi-ridham-benign", "hinglish", 14, lambda p: (p.language == "hinglish") & (p.source == "ridham_synth") & (p.label == "benign")),
    ("hi-chat-benign", "hinglish", 8, lambda p: (p.language == "hinglish") & (p.source == "pjbrav_hinglish") & (p.label == "benign")),
    # --- English (70)
    ("en-family", "en", 4, lambda p: (p.language == "en") & (p.source == "imc25_smishing") & (p.scam_type == "hey mum/dad")),
    ("en-stranger", "en", 3, lambda p: (p.language == "en") & (p.source == "imc25_smishing") & (p.scam_type == "wrong number")),
    ("en-secrecy", "en", 5, lambda p: (p.language == "en") & (p.label == "scam") & p.text.str.contains(SECRECY_RX, case=False)),
    ("en-imc-india", "en", 20, lambda p: (p.language == "en") & (p.source == "imc25_smishing") & (p.country == "IND") & (p.label == "scam")),
    ("en-news-scam", "en", 8, lambda p: (p.language == "en") & (p.source == "kaggle_india_social_fraud") & (p.origin == "real") & (p.label == "scam")),
    ("en-news-benign", "en", 14, lambda p: (p.language == "en") & (p.source == "kaggle_india_social_fraud") & (p.origin == "real") & (p.label == "benign")),
    ("en-promo", "en", 11, lambda p: (p.language == "en") & (p.source == "scam_ham_india") & (p.label == "spam")),
    ("en-chat-benign", "en", 5, lambda p: (p.language == "en") & (p.source == "scam_ham_india") & (p.label == "benign")
        & ~p.text.str.contains(STOCKS_RX, case=False)),
    # --- Tamil-English (25)
    ("ta-ridham-scam", "ta_en", 8, lambda p: (p.language == "ta_en") & (p.source == "ridham_synth") & (p.label == "scam")),
    ("ta-smishing", "ta_en", 7, lambda p: (p.language == "ta_en") & (p.source == "tanglish_smishing")
        & ~p.scam_type.fillna("").str.contains("premium-rate|advance-fee")),   # those are translated UK spam
    ("ta-benign", "ta_en", 10, lambda p: (p.language == "ta_en") & (p.source == "ridham_synth") & (p.label == "benign")),
    # --- Telugu-English (25)
    ("te-ridham-scam", "te_en", 8, lambda p: (p.language == "te_en") & (p.source == "ridham_synth") & (p.label == "scam")),
    ("te-indiascam-scam", "te_en", 7, lambda p: (p.language == "te_en") & (p.source == "kaggle_indiascam9") & (p.label == "scam")),
    ("te-benign", "te_en", 10, lambda p: (p.language == "te_en") & (p.source == "ridham_synth") & (p.label == "benign")),
]
FILES = {"pilot_core_150.json": ["hinglish", "en"], "pilot_tamil_25.json": ["ta_en"], "pilot_telugu_25.json": ["te_en"]}
assert sum(s[2] for s in STRATA) == 200


# ---------------------------------------------------------------- privacy
# Order matters: e-mail before UPI id, phone before long number.
_MASKS = [
    # Dataset authors' dummy links and UPI ids: they appear only in scams, so they give the answer away.
    (re.compile(r"hxxps?://\S+?\[\.\]invalid(?:/\S*)?", re.I), "<URL>"),
    (re.compile(r"[\w.-]*@[\w.-]*(?:fakeupi|valid\.example)[\w.-]*", re.I), "<UPI_ID>"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[a-z]{2,}(?:\.[a-z]{2,})?\b", re.I), "<EMAIL>"),
    (re.compile(r"\b[\w.-]{2,}@[a-z]{2,}\b", re.I), "<UPI_ID>"),
    (re.compile(r"(?<![\w/])(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"), "<PHONE_NUMBER>"),
    (re.compile(r"wa\.me/\d+"), "wa.me/<PHONE_NUMBER>"),
    (re.compile(r"(?<![\w/.])\+?\d{9,}(?!\d)"), "<NUMBER>"),
]


def mask(text: str) -> str:
    """Hide phone numbers, e-mails, UPI ids and long account numbers. Links are kept
    because the domain is a useful signal; Label Studio shows them as plain text."""
    for rx, tag in _MASKS:
        text = rx.sub(tag, text)
    return text


# ---------------------------------------------------------------- sampling
def usable(p: pd.DataFrame) -> pd.Series:
    t = p.text
    ok = t.str.len().between(25, 420) & p.channel.ne("email") & ~t.str.startswith("[")
    ok &= ~t.str.contains(r"£|^Subject:|Ã|fakesite|\[Fake", regex=True)
    ok &= t.str.count(r"<[A-Z_]+>") <= 4                      # too masked to understand
    ok &= ~t.str.contains(r"[Ѐ-ӿ]", regex=True)     # look-alike Cyrillic letters (robustness set, not pilot)
    cm = p.language.isin(["hinglish", "ta_en", "te_en"])
    really_mixed = t.map(lambda x: romanized_language(x)[0]) == p.language
    return ok & (~cm | really_mixed)


def pick(cands: pd.DataFrame, n: int, taken: list[set]) -> list[int]:
    """Take n rows, spread over scam types, skipping near-copies of anything already taken."""
    # Order by a hash of the id, so excluding one message never reshuffles the others.
    shuffled = cands.loc[cands.uid.map(lambda u: hashlib.md5(f"{SEED}:{u}".encode()).hexdigest()).sort_values().index]
    turn = shuffled.groupby(shuffled.scam_type.fillna("-")).cumcount()   # round-robin over types
    chosen = []
    for i in turn.sort_values(kind="stable").index:
        words = set(dedup_key(cands.at[i, "text"]).split())
        if any(len(words & w) / len(words | w) > MAX_JACCARD for w in taken):
            continue
        taken.append(words)
        chosen.append(i)
        if len(chosen) == n:
            return chosen
    raise SystemExit(f"only {len(chosen)} of {n} messages available")


def task(r) -> dict:
    pre = lambda name, value: {"from_name": name, "to_name": "text", "type": "choices", "value": {"choices": [value]}}
    return {"data": {"text": r.text, "pilot_id": r.pilot_id},
            "predictions": [{"model_version": "prefill", "result": [pre("language", r.language), pre("script", r.script)]}]}


def main():
    pool = pd.read_parquet(POOL)
    excluded = set()
    if EXCLUDE_FILE.exists():
        excluded = {ln.split("#")[0].strip() for ln in EXCLUDE_FILE.read_text("utf-8").splitlines()} - {""}
    pool = pool[pool.language.isin(["en", "hinglish", "ta_en", "te_en"]) & ~pool.uid.isin(excluded)]
    pool = pool[usable(pool)].copy()

    parts, taken = [], []
    for name, group, n, cond in STRATA:
        cands = pool[cond(pool)]
        try:
            got = pool.loc[pick(cands, n, taken)].copy()
        except SystemExit as e:
            raise SystemExit(f"{name}: {e}")
        got["stratum"], got["group"] = name, group
        parts.append(got)
    pilot = pd.concat(parts)
    pilot["text"] = pilot.text.map(mask)
    pilot = pilot.sample(frac=1, random_state=SEED).reset_index(drop=True)
    pilot["pilot_id"] = [f"P{i:03d}" for i in range(1, len(pilot) + 1)]
    assert len(pilot) == 200 and pilot.uid.is_unique and pilot.text.is_unique

    OUT.mkdir(parents=True, exist_ok=True)
    for fname, groups in FILES.items():
        tasks = [task(r) for r in pilot[pilot.group.isin(groups)].itertuples()]
        assert len(tasks) == int(re.search(r"\d+", fname).group())
        (OUT / fname).write_text(json.dumps(tasks, ensure_ascii=False, indent=1), "utf-8")
    key = ["pilot_id", "group", "stratum", "label", "origin", "source", "uid", "dup_group", "weak_tactics", "text"]
    pilot[key].to_csv(OUT / "pilot_key_DO_NOT_SHARE.csv", index=False, encoding="utf-8-sig")
    ct = lambda c: "\n".join([f"| {c} | " + " | ".join(x.columns) + " |\n|---|" + "---:|" * x.shape[1]] +
                             [f"| {i} | " + " | ".join(map(str, v)) + " |" for i, v in zip(x.index, x.values)]
                             ) if (x := pd.crosstab(pilot[c], pilot.group, margins=True, margins_name="total")) is not None else ""
    (OUT / "pilot_report.md").write_text(
        "# Pilot sample (200 messages)\n\n`label` and `origin` come from the source datasets, not from annotators.\n\n"
        + "\n\n".join(ct(c) for c in ("label", "origin", "source", "stratum")) + "\n", "utf-8")
    print((OUT / "pilot_report.md").read_text("utf-8"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
