"""Merge every downloaded source (data/raw) into one candidate pool.

Usage:  python scripts/build_pool.py [--keep-langs en hinglish ta_en te_en hi roman_urdu]

Outputs (data/interim/):
  pool.parquet      all kept messages in one schema (see COLUMNS)
  pool.csv          same, UTF-8 with BOM so Excel shows Hindi/Tamil correctly
  pool_report.md    counts by source, label, language, origin, tactics + what was dropped

Every message keeps a pointer to where it came from, its licence and whether it is real,
so later steps (annotation sampling, train/test split, release) can filter on those.
"""
import argparse
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta import tactics as T  # noqa: E402
from sta.sources import SOURCES  # noqa: E402
from sta.text import clean_text, dedup_key, detect_language, india_context, romanized_language, script_of  # noqa: E402

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "interim"

COLUMNS = [
    "uid", "text", "label", "orig_label", "scam_type", "language", "language_src", "script",
    "channel", "country", "india_context", "origin", "is_synthetic", "human_audited",
    "weak_tactics", "weak_tactics_src", "explanation", "source", "source_id", "licence",
    "redistributable", "role", "dup_group", "also_in",
]
LABELS = {"scam", "spam", "benign", "unclear"}
ORIGINS = ["real", "unknown", "translated", "template", "synthetic"]  # priority order for de-dup

LANG_NAMES = {
    "english": "en", "en": "en", "hindi": "hi", "hi": "hi", "hinglish": "hinglish",
    "ta_en": "ta_en", "te_en": "te_en", "bn_en": "bn_en", "mr_en": "mr_en", "urdu": "ur",
}


# ---------------------------------------------------------------- helpers
def rows(source, df, **cols):
    """Build a standard frame from a source frame. Each kwarg is a column or a callable(row)."""
    out = pd.DataFrame(index=df.index)
    for k, v in cols.items():
        out[k] = df.apply(v, axis=1) if callable(v) else v
    out["source"] = source
    return out


def read_parquets(prefix):
    files = sorted(RAW.glob(f"{prefix}__*.parquet"))
    if not files:
        raise FileNotFoundError(f"no files for {prefix}; run scripts/download_sources.py")
    return pd.concat([pd.read_parquet(f).assign(_file=f.stem) for f in files], ignore_index=True)


def read_zip_member(zname, member, **kw):
    with zipfile.ZipFile(RAW / zname) as z:
        data = z.read(member)
    if member.endswith(".jsonl"):
        return pd.read_json(io.BytesIO(data), lines=True)
    return pd.read_csv(io.BytesIO(data), **kw)


# ---------------------------------------------------------------- loaders (one per source)
def load_ridham():
    d = read_parquets("ridham_synth")
    return rows("ridham_synth", d,
                source_id=d.row_id, text=d.text, orig_label=d.label,
                label=d.label.map({"scam": "scam", "safe": "benign"}),
                scam_type=d.scam_type.replace("none", None), given_lang=d.language,
                channel="sms", origin="synthetic",
                human_audited=d.audit_action.isin(["keep", "flip"]))


def load_tanglish():
    d = pd.read_csv(RAW / "tanglish_smishing.csv")
    return rows("tanglish_smishing", d,
                source_id=d.id, text=d.message, orig_label=d.label, label="scam",
                scam_type=d.scam_category, given_lang="ta_en", channel="sms", origin="synthetic",
                explanation=d.red_flags,
                weak_tactics=d.red_flags.map(T.from_free_text), weak_tactics_src="red_flags_keywords")


def load_pjbrav():
    d = pd.read_csv(RAW / "pjbrav_hinglish.csv")
    return rows("pjbrav_hinglish", d,
                source_id=d.index.astype(str), text=d.text, orig_label=d.label,
                label=d.label.map({"spam": "spam", "ham": "benign"}), channel="sms", origin="unknown")


def load_scamshield_in():
    d = read_parquets("scamshield_in")
    d = d[d.label.notna()].copy()            # only the 578 labelled rows are real data
    return rows("scamshield_in", d,
                source_id=d.index.astype(str), text=d.message, orig_label=d.label,
                label=d.label.map({"fraud": "scam", "legit": "benign"}), scam_type=d.fraud_type,
                channel="sms", origin="unknown", explanation=d.explanation,
                weak_tactics=d.apply(lambda r: T.from_free_text(r.explanation) if r.label == "fraud" else [], axis=1),
                weak_tactics_src="explanation_keywords")


def load_rasheq():
    d = read_parquets("rasheq_scamshield")
    d = d[d.channel.isin(["sms", "chat"])].copy()      # e-mails are a different genre
    origin = d.origin.map({"real": "real", "written": "synthetic", "translated": "translated"})
    return rows("rasheq_scamshield", d,
                source_id=d._file + ":" + d.index.astype(str), text=d.text, orig_label=d.label,
                label=d.label.map({"scam": "scam", "spam": "spam", "safe": "benign"}),
                scam_type=d.family, channel=d.channel, origin=origin.fillna("unknown"))


def load_scam_ham_india():
    d = read_parquets("scam_ham_india")
    return rows("scam_ham_india", d,
                source_id=d.index.astype(str), text=d.text, orig_label=d.label,
                label=d.label.map({"spam": "spam", "ham": "benign"}),
                channel="sms", country="IND", origin="real")


def load_imc25():
    d = pd.read_csv(RAW / "imc25_smishing.csv", low_memory=False)
    lures = d.lure_principles.fillna("").str.split(",")
    return rows("imc25_smishing", d,
                source_id=d.index.astype(str), text=d.text, orig_label="smishing",
                label=d.scam_type.map(lambda s: "spam" if s == "spam" else "scam"),
                scam_type=d.scam_type, given_lang=d.language.str.lower(), channel="sms",
                country=d.original_network_country, origin="real",
                weak_tactics=lures.map(lambda v: T.from_list(v, T.IMC_LURES)),
                weak_tactics_src="imc_lure_principles", explanation=d.translation)


def load_roman_urdu():
    d = pd.read_excel(RAW / "roman_urdu_smishing.xlsx")
    return rows("roman_urdu_smishing", d,
                source_id=d.ID.astype(str), text=d.Raw_text, orig_label=d.Labels.astype(str),
                label=d.Labels.map({1: "scam", 0: "benign"}), scam_type=d.Source_Type,
                given_lang="roman_urdu", channel="sms", country="PAK", origin="unknown")


SID_ORIGIN = {"Synthetic_Tier_C": "synthetic", "ysangam/Indian_Cyber_Scam_Hinglish": "template",
              "UCI_SMS_Spam": "real", "Indian_Telecom_SMS": "real"}


def load_sid():
    d = read_parquets("sid_scamshield")
    return rows("sid_scamshield", d,
                source_id=d.id, text=d.text, orig_label=d.is_scam.astype(str),
                label=d.is_scam.map({1: "scam", 0: "benign"}), scam_type=d.head2_scam_intent,
                given_lang=d.language.str.lower(), channel="sms",
                origin=d.source_dataset.map(SID_ORIGIN).fillna("unknown"),
                weak_tactics=d.head1_social_engineering.map(lambda f: T.from_flags(f, T.SID_HEAD1)),
                weak_tactics_src="sid_head1_machine")


def load_scamguard():
    d = read_parquets("scamguardbench")
    d = d[d.language == "en"].copy()
    return rows("scamguardbench", d,
                source_id=d.item_id, text=d.text, orig_label=d.verdict,
                label=d.verdict.map({"scam_likely": "scam", "suspicious": "unclear", "no_indicators": "benign"}),
                scam_type=d.confusable_class, given_lang="en", channel=d.channel,
                origin=d.kind.map({"public": "real", "synthetic": "synthetic"}).fillna("unknown"),
                weak_tactics=d.tactics.map(lambda v: T.from_list(list(v) if v is not None else [], T.SCAMGUARD)),
                weak_tactics_src="scamguard_tactics")


def load_kaggle_social():
    with zipfile.ZipFile(RAW / "kaggle_india_social_fraud.zip") as z:
        member = z.namelist()[0]
    d = read_zip_member("kaggle_india_social_fraud.zip", member)
    chan = d.platform_found.str.lower().map(lambda p: "sms" if p == "sms" else ("chat" if "whatsapp" in str(p) or "telegram" in str(p) else "other"))
    return rows("kaggle_india_social_fraud", d,
                source_id=d.index.astype(str), text=d.message_text, orig_label=d.category,
                label=d.label.map({1: "scam", 0: "benign"}), scam_type=d.category, given_lang="en",
                channel=chan, country="IND",
                origin=d.is_synthetic.map(lambda s: "synthetic" if s else "real"),
                explanation=d.source_url)


def load_indiascam9():
    reg = {"english_india": "en", "devanagari_hindi": "hi", "romanized_hinglish": "hinglish", "regional_romanized": None}
    lab = lambda l: "benign" if l == "legit_safe" else ("spam" if l == "legit_promo" else "scam")
    t = read_zip_member("kaggle_indiascam9.zip", "train.jsonl")
    comp = t.completion.map(json.loads)
    tr = rows("kaggle_indiascam9", t,
              source_id="train:" + t.index.astype(str), text=t.prompt, orig_label=t.label,
              label=t.label.map(lab), scam_type=t.label, given_lang=t.register.map(reg),
              channel=t.channel.replace({"whatsapp": "chat"}), country="IND", origin="synthetic",
              weak_tactics=comp.map(lambda c: T.from_list(c.get("tags", []), T.INDIASCAM)),
              weak_tactics_src="indiascam_llm_tags", explanation=comp.map(lambda c: c.get("why")))
    b = read_zip_member("kaggle_indiascam9.zip", "testset.jsonl")
    be = rows("kaggle_indiascam9", b,
              source_id="bench:" + b.index.astype(str), text=b.prompt, orig_label=b.label,
              label=b.label.map(lab), scam_type=b.label, given_lang=b.register.map(reg),
              channel="sms", country="IND", origin="unknown")
    return pd.concat([tr, be], ignore_index=True)


LOADERS = [load_imc25, load_scam_ham_india, load_kaggle_social, load_rasheq, load_scamshield_in,
           load_pjbrav, load_roman_urdu, load_ridham, load_tanglish, load_indiascam9, load_sid,
           load_scamguard]


# ---------------------------------------------------------------- language resolution
def resolve_language(text, given):
    """Use the source's language when it is specific; re-check 'en' (Hinglish hides there)."""
    sc = script_of(text)
    g = LANG_NAMES.get(str(given).lower(), str(given).lower()) if given and given == given else None
    if g == "roman_urdu":
        return "roman_urdu", "given", sc
    if sc == "latin":
        guess, hits = romanized_language(text)
        if g in (None, "en", "hinglish", "ta_en", "te_en") and guess in ("hinglish", "ta_en", "te_en"):
            return guess, ("heuristic" if g is None else ("given" if g == guess else "given+heuristic")), sc
        if g in ("hi",) and guess == "hinglish":
            return "hinglish", "given+heuristic", sc
        if g:
            return g, "given", sc
        return guess, "heuristic", sc
    if g and g not in ("en",):
        return g, "given", sc
    return detect_language(text), "heuristic", sc


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-langs", nargs="*", default=["en", "hinglish", "ta_en", "te_en", "hi", "roman_urdu"])
    ap.add_argument("--min-chars", type=int, default=12)
    ap.add_argument("--max-chars", type=int, default=1200)
    args = ap.parse_args()

    frames, dropped = [], Counter()
    for fn in LOADERS:
        df = fn()
        print(f"  loaded {df.source.iloc[0]:<28} {len(df):>7,}")
        frames.append(df)
    pool = pd.concat(frames, ignore_index=True)
    n_loaded = len(pool)

    # --- standardise columns
    for c in COLUMNS + ["given_lang"]:
        if c not in pool.columns:
            pool[c] = None
    pool["text"] = pool.text.map(clean_text)
    pool["weak_tactics"] = pool.weak_tactics.map(lambda v: list(v) if isinstance(v, (list, tuple)) else [])
    pool.loc[pool.weak_tactics.map(len) == 0, "weak_tactics_src"] = None
    pool["human_audited"] = pool.human_audited.astype("boolean").fillna(False).astype(bool)
    pool["channel"] = pool.channel.fillna("unknown")
    pool["origin"] = pool.origin.fillna("unknown")
    pool["is_synthetic"] = pool.origin.map({"real": False, "synthetic": True, "template": True, "translated": True})
    meta = {k: (v["licence"], v["redistributable"]) for k, v in SOURCES.items()}
    pool["licence"] = pool.source.map(lambda s: meta[s][0])
    pool["redistributable"] = pool.source.map(lambda s: meta[s][1])
    pool["source_id"] = pool.source_id.astype(str)
    pool["uid"] = pool.source + ":" + pool.source_id

    # --- filters
    m_len = pool.text.str.len().between(args.min_chars, args.max_chars)
    dropped["too short / too long"] = int((~m_len).sum())
    pool = pool[m_len]
    m_lab = pool.label.isin(LABELS)
    dropped["missing label"] = int((~m_lab).sum())
    pool = pool[m_lab].copy()

    # --- language, script, India context
    res = [resolve_language(t, g) for t, g in zip(pool.text, pool.given_lang)]
    pool["language"], pool["language_src"], pool["script"] = zip(*res)
    m_lang = pool.language.isin(args.keep_langs)
    for lang, n in pool.loc[~m_lang, "language"].value_counts().items():
        dropped[f"language not in scope: {lang}"] = int(n)
    pool = pool[m_lang].copy()
    indian_sources = {"scam_ham_india", "kaggle_india_social_fraud", "scamshield_in", "pjbrav_hinglish",
                      "ridham_synth", "tanglish_smishing", "kaggle_indiascam9"}
    pool["india_context"] = (pool.source.isin(indian_sources) | pool.country.eq("IND")
                             | pool.language.isin(["hinglish", "ta_en", "te_en", "hi"])
                             | pool.text.map(india_context))

    # --- de-duplicate: same key = same message. Keep the most trustworthy copy.
    pool["dup_group"] = pool.text.map(dedup_key)
    pool["_prio"] = pool.origin.map({o: i for i, o in enumerate(ORIGINS)})
    pool = pool.sort_values(["_prio", "human_audited", "redistributable"], ascending=[True, False, False], kind="stable")
    groups = pool.groupby("dup_group", sort=False)
    also = groups.source.agg(lambda s: sorted(set(s)))
    # labels from different sources for the same text: keep a note if they disagree
    n_label_conflicts = int((groups.label.nunique() > 1).sum())
    before = len(pool)
    pool = pool.drop_duplicates("dup_group", keep="first").copy()
    dropped["exact / near-exact duplicates"] = before - len(pool)
    pool["also_in"] = pool.dup_group.map(also).map(lambda v: [s for s in v])
    pool["dup_group"] = pd.factorize(pool.dup_group)[0]

    # --- role: real messages are candidates for evaluation, everything else for training
    pool["role"] = pool.origin.map(lambda o: "eval_candidate" if o == "real" else "train_candidate")

    pool = pool[COLUMNS].reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pool.to_parquet(OUT / "pool.parquet", index=False)
    csv = pool.copy()
    for c in ("weak_tactics", "also_in"):
        csv[c] = csv[c].map(lambda v: "|".join(v))
    csv.to_csv(OUT / "pool.csv", index=False, encoding="utf-8-sig")
    write_report(pool, n_loaded, dropped, n_label_conflicts)
    print(f"\n  pool: {len(pool):,} messages (from {n_loaded:,} loaded) -> {OUT}")


def table(series_counts, header):
    lines = [f"| {header} | count |", "|---|---:|"]
    lines += [f"| {k} | {v:,} |" for k, v in series_counts.items()]
    return "\n".join(lines)


def crosstab_md(df, a, b):
    ct = pd.crosstab(df[a], df[b], margins=True, margins_name="total")
    head = f"| {a} \\ {b} | " + " | ".join(map(str, ct.columns)) + " |"
    sep = "|---|" + "---:|" * len(ct.columns)
    body = [f"| {i} | " + " | ".join(f"{v:,}" for v in r) + " |" for i, r in ct.iterrows()]
    return "\n".join([head, sep] + body)


def write_report(pool, n_loaded, dropped, n_label_conflicts):
    wt = Counter(t for v in pool.weak_tactics for t in v)
    real_cm = pool[(pool.origin == "real") & pool.language.isin(["hinglish", "ta_en", "te_en"])]
    md = [
        "# Candidate pool report", "",
        f"Loaded **{n_loaded:,}** messages from {pool.source.nunique()} sources; kept **{len(pool):,}** after filtering and de-duplication.", "",
        f"- Real messages: **{(pool.origin == 'real').sum():,}** (eval candidates)",
        f"- India-context messages: **{pool.india_context.sum():,}**",
        f"- Real code-mixed (Hinglish/Tanglish/Telugu-English): **{len(real_cm):,}**  <- this is why we collect our own",
        f"- Duplicate groups where sources gave different labels: {n_label_conflicts:,}", "",
        "## By source and label", crosstab_md(pool, "source", "label"), "",
        "## By language and origin", crosstab_md(pool, "language", "origin"), "",
        "## India-context messages: language x label", crosstab_md(pool[pool.india_context], "language", "label"), "",
        "## Weak tactic labels (first guesses, not gold)", table(dict(wt.most_common()), "tactic"), "",
        table(pool.weak_tactics_src.value_counts().to_dict(), "weak label source"), "",
        "## Dropped", table(dict(dropped), "reason"), "",
        "## Notes",
        "- `weak_tactics` come from each source's own labels mapped to our 10 tactics (src/sta/tactics.py). They are noisy; use them only to sample and pre-sort for annotation, and as baselines.",
        "- `language` for romanized text is a lexicon guess; annotators confirm it.",
        "- `redistributable = False` rows (GitHub sets without a licence) can be used for research but their text must not be published in our dataset.",
        "- `dup_group` marks messages that are the same after removing links/numbers; keep each group inside one split to avoid train/test leakage.",
    ]
    (OUT / "pool_report.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
