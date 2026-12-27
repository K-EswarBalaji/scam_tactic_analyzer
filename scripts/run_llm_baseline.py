"""LLM comparison: ask Gemini (zero-shot, tactic definitions only) to label the test messages.

Not Claude on purpose: Claude drafted the labels, so it would agree with itself.
Key: put one line  GEMINI_API_KEY=...  in the project's .env file (git-ignored), or set the env var.
  python scripts/run_llm_baseline.py              # resumes; answers are cached in results/llm_raw/
  python scripts/run_llm_baseline.py --model gemini-2.5-flash
Writes results/pred_<model>.jsonl and results/<model>.json (same scores as the other systems).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta.evaluate import report  # noqa: E402
from sta.tactics import TACTICS  # noqa: E402

PROMPT = """You analyse SMS/WhatsApp messages (English, Hinglish, Tanglish, Telugu-English) for scam manipulation tactics.

Tactics (a message can use several, or none):
- URGENCY: pressure to act fast (now, today, within 24 hours, last chance).
- AUTHORITY: claims to be a bank, government, police, company or official. Only on scam messages.
- REWARD: says the person HAS won or WILL get a prize, cashback, refund or gift. A mere chance to win is TOO_GOOD_OFFER.
- THREAT: warns of a bad result (account blocked, legal action, fine, arrest).
- CRED_REQUEST: asks for OTP, PIN, password, KYC, card or account details.
- PAYMENT_REQUEST: asks to pay, send money or transfer a fee (not a friend casually asking for money back).
- LINK_OR_APP: asks to click a link, call/message a number, scan a QR, or install an app.
- TOO_GOOD_OFFER: unrealistic earnings, loans, jobs, discounts or a chance to win something big.
- SECRECY: asks to keep it secret or not tell anyone / the bank.
- EMOTIONAL: plays on fear for a loved one, sympathy, love or loneliness.

For each tactic you find, copy the exact evidence phrases from the message (word for word, short).
Also decide whether the whole message is a scam.

Answer only with JSON: {"scam": true/false, "tactics": {"TACTIC_NAME": ["phrase", ...], ...}}

Message:
"""


def api_key():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text("utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY":   # tolerate spaces and quotes around the key
                return value.strip().strip("\"'")
    return os.environ.get("GEMINI_API_KEY")


def ask(model, key, text):
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT + text}]}],
                       "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}).encode()
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 5:   # free-tier rate limit or busy: wait and retry
                time.sleep(30 * (attempt + 1))
                continue
            sys.exit(f"Gemini error {e.code}: {e.read().decode()[:500]}")


def to_pred(rec, answer):
    """Turn Gemini's JSON into our prediction format; phrases not found in the message are dropped."""
    try:
        d = json.loads(answer)
    except json.JSONDecodeError:
        d = {}
    found = {t: v for t, v in (d.get("tactics") or {}).items() if t in TACTICS}
    spans = []
    for t, phrases in found.items():
        for p in phrases if isinstance(phrases, list) else []:
            if p.strip():
                for h in re.finditer(re.escape(p.strip()), rec["text"], re.I):
                    spans.append(dict(start=h.start(), end=h.end(), text=h.group(), tactic=t))
    return dict(id=rec["id"], verdict="scam" if d.get("scam") else "benign", tactics=list(found), spans=spans)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gemini-2.5-flash")
    ap.add_argument("--gold", default="annotation/pilot/test200_gold.jsonl")
    ap.add_argument("--wait", type=float, default=7, help="seconds between calls (free tier ~10 per minute)")
    args = ap.parse_args()
    key = api_key()
    if not key:
        sys.exit("No key: add GEMINI_API_KEY=... to the .env file in the project folder.")
    gold = [json.loads(x) for x in (ROOT / args.gold).read_text("utf-8").splitlines()]
    cache = ROOT / "results" / "llm_raw" / args.model
    cache.mkdir(parents=True, exist_ok=True)
    pred = []
    for i, r in enumerate(gold, 1):
        f = cache / f"{r['id']}.json"
        if not f.exists():
            f.write_text(ask(args.model, key, r["text"]), "utf-8")
            print(f"{i}/{len(gold)} {r['id']}", flush=True)
            time.sleep(args.wait)
        pred.append(to_pred(r, f.read_text("utf-8")))
    out = ROOT / "results"
    (out / f"pred_{args.model}.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pred), "utf-8")
    scores = report(gold, pred)
    (out / f"{args.model}.json").write_text(json.dumps(scores, indent=1), "utf-8")
    for g, s in scores.items():
        print(f"{g:9} macro-F1 {100 * s['macro_f1']:.1f}  scam-F1 {100 * s['scam_f1']:.1f}  phrase-F1 {100 * s['phrase_f1']:.1f}")


if __name__ == "__main__":
    main()
