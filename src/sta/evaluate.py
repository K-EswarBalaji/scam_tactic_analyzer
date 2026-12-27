"""Scores for every system, so all models are compared the same way.

A record (gold or predicted) is a dict with: id, verdict, tactics (list), and optionally spans
(list of {start, end, tactic}). Predictions without spans get no phrase score.
"""
import re

from .tactics import TACTICS


def _f1(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def tactic_scores(gold, pred):
    """Per-tactic precision/recall/F1 and macro-F1 over the tactics that occur in gold."""
    out = {}
    for t in TACTICS:
        g = {x["id"] for x in gold if t in x["tactics"]}
        p = {x["id"] for x in pred if t in x["tactics"]}
        out[t] = dict(zip(("p", "r", "f1"), _f1(len(g & p), len(p - g), len(g - p))), support=len(g))
    present = [t for t in TACTICS if out[t]["support"]]
    out["macro_f1"] = sum(out[t]["f1"] for t in present) / len(present) if present else 0.0
    return out


def scam_f1(gold, pred):
    """Scam vs everything else (benign, promotional, unsure)."""
    g = {x["id"] for x in gold if x["verdict"] == "scam"}
    p = {x["id"] for x in pred if x["verdict"] == "scam"}
    return _f1(len(g & p), len(p - g), len(g - p))[2]


def false_alarms(gold, pred):
    """Share of genuine messages (benign or promotional, not unsure) called a scam: all of them, and the
    'hard' ones that use scam-like tactics (real OTP alerts, offers). None if there are none."""
    p = {x["id"] for x in pred if x["verdict"] == "scam"}
    neg = [x for x in gold if x["verdict"] in ("benign", "promotional")]
    hard = [x for x in neg if x["tactics"]]
    rate = lambda g: sum(x["id"] in p for x in g) / len(g) if g else None  # noqa: E731
    return rate(neg), rate(hard)


def _word_tags(rec):
    words = [m.span() for m in re.finditer(r"\w+", rec["text"])]
    return {(rec["id"], i, s["tactic"]) for s in rec.get("spans", [])
            for i, (a, b) in enumerate(words) if a < s["end"] and b > s["start"]}


def phrase_f1(gold, pred):
    """Word-level F1 of highlighted evidence: a word counts if both sides mark it with the same tactic."""
    if not any("spans" in x for x in pred):
        return None
    text = {x["id"]: x["text"] for x in gold}
    g = set().union(*(_word_tags(x) for x in gold))
    p = set().union(*(_word_tags({**x, "text": text[x["id"]]}) for x in pred))
    return _f1(len(g & p), len(p - g), len(g - p))[2]


def report(gold, pred):
    """All scores, overall and per language group."""
    pred = {x["id"]: x for x in pred}
    missing = [x["id"] for x in gold if x["id"] not in pred]
    assert not missing, f"no prediction for {missing[:5]}"
    rows = {}
    for lang in [None] + sorted({x["language"] for x in gold}):
        g = [x for x in gold if lang in (None, x["language"])]
        p = [pred[x["id"]] for x in g]
        ts = tactic_scores(g, p)
        fa, fa_hard = false_alarms(g, p)
        rows[lang or "all"] = dict(n=len(g), macro_f1=ts["macro_f1"], scam_f1=scam_f1(g, p),
                                   phrase_f1=phrase_f1(g, p), false_alarm=fa, false_alarm_hard=fa_hard,
                                   per_tactic={t: ts[t] for t in TACTICS})
    return rows
