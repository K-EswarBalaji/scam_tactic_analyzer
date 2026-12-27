"""Demo: paste a message, get the verdict and the highlighted tactics.

  python demo/app.py            then open http://127.0.0.1:5000
  python demo/app.py --phone    also reachable from a phone on the same Wi-Fi (prints the address)
Uses the trained model in results/model_xlmr-all/ (runs on CPU, ~1 s per message).
"""
import json
import sys
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[1] / "results" / "model_xlmr-all"
if not (MODEL_DIR / "weights.pt").exists():
    sys.exit(f"The trained model is not in {MODEL_DIR}.\nIt is not part of this repository: train it with "
             "kaggle/train_on_kaggle.ipynb and unzip model_xlmr-all.zip there (see README.md).")
if __name__ == "__main__":   # the imports below are slow, so say something first
    print("Loading the model, this can take up to a minute. Do not press Ctrl+C ...", flush=True)

import torch  # noqa: E402
from flask import Flask, jsonify, request, send_file, send_from_directory  # noqa: E402
from transformers import AutoConfig, AutoTokenizer  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
from train_tactic_model import TacticModel, parts as tok_parts, predict  # noqa: E402
from sta.evaluate import report  # noqa: E402
from sta.links import check_links  # noqa: E402
from sta.text import script_of, undisguise  # noqa: E402

info = json.loads((MODEL_DIR / "info.json").read_text("utf-8"))
tok = AutoTokenizer.from_pretrained(MODEL_DIR)
model = TacticModel(info["base"], AutoConfig.for_model(**info["config"]) if "config" in info else None)   # offline; an older model zip has no config and downloads the base
model.load_state_dict(torch.load(MODEL_DIR / "weights.pt", map_location="cpu"))
model.eval()


def parts(text):
    """Long messages are read in overlapping parts (see train_tactic_model.parts)."""
    return tok_parts(tok, text, info["max_len"], info.get("part", 40))


def check(text):
    """Model answer for one message of any length: highest scam score, all tactics and phrases found in any part."""
    original = text
    text, pos, hidden = undisguise(text)   # read "bl0cked" and "O T P" the way a person does
    cuts = parts(text)
    res = predict(model, tok, [dict(id=0, text=text[a:b]) for a, b in cuts], info["max_len"], "cpu")
    def whole(i, step):   # the model marks word pieces ("ne 25 lakh"); show whole words ("Aapne 25 lakh")
        while 0 < i < len(text) and text[i - 1].isalnum() and text[i].isalnum():
            i += step
        return i

    spans = []
    for s in sorted((dict(s, start=whole(s["start"] + a, -1), end=whole(s["end"] + a, 1)) for (a, _), r in zip(cuts, res) for s in r["spans"]),
                    key=lambda s: (s["tactic"], s["start"])):
        if spans and spans[-1]["tactic"] == s["tactic"] and s["start"] <= spans[-1]["end"]:
            spans[-1]["end"] = max(spans[-1]["end"], s["end"])   # same phrase seen in two overlapping parts
        else:
            spans.append(s)
    for s in spans:   # back to positions in the message as it was pasted
        s["start"], s["end"] = pos[s["start"]], pos[s["end"] - 1] + 1
        s["text"] = original[s["start"]:s["end"]]
    top = max(res, key=lambda r: r["scam_prob"])
    return dict(verdict=top["verdict"], scam_prob=top["scam_prob"], spans=spans, parts=len(cuts), hidden=hidden,
                tactics=[t for t in info["tactics"] if any(t in r["tactics"] for r in res)])


def notice(text, n_parts):
    """A warning when the result is less reliable than the test scores suggest."""
    text = undisguise(text)[0]   # fancy or look-alike letters are read as English
    if script_of(text) not in ("latin", "none"):
        return "This message uses letters other than English ones. The model was tested only on English letters, so do not rely on this result."
    if len(text.split()) < 5:
        return "This is very short. Paste the whole message for a useful result."
    if n_parts > 1:
        return f"Long message: read in {n_parts} parts. The score is from the most suspicious part. False alarms are more common in long messages."
    return ""


def accuracy():
    """Test scores for the "How accurate is it?" panel, read from the saved predictions so they never go stale."""
    if not (ROOT / "annotation/pilot/test200_gold.jsonl").exists():   # not in the public copy; the page keeps its written numbers
        return {}
    gold = [json.loads(x) for x in (ROOT / "annotation/pilot/test200_gold.jsonl").read_text("utf-8").splitlines()]
    res = ROOT / "results"
    out = {}
    for key, pattern in (("model", f"pred_{MODEL_DIR.name[len('model_'):]}_s*.jsonl"), ("llm", "pred_gemini-2.5-flash.jsonl")):
        for d in [res] + sorted(res.glob("run*"), reverse=True):   # newest run first
            files = sorted(d.glob(pattern))
            if files:
                rows = [report(gold, [json.loads(x) for x in f.read_text("utf-8").splitlines()])["all"] for f in files]
                out[key] = {m: round(100 * sum(r[m] for r in rows) / len(rows)) for m in ("macro_f1", "scam_f1", "false_alarm")}
                break
    return out


ACCURACY = accuracy()
app = Flask(__name__, static_folder="ocr")   # /ocr/...: the screenshot reader (Tesseract.js), runs in the browser
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024   # 2,000 characters need far less; refuse anything bigger unread


@app.after_request
def protect(r):
    """The page may only talk to this server, and other sites may not put it in a frame."""
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; connect-src 'self' data:; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'")
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    return r


@app.get("/fonts/<path:name>")
def fonts(name):
    return send_from_directory(Path(__file__).with_name("fonts"), name)


@app.get("/accuracy")
def accuracy_route():
    return jsonify(ACCURACY)


@app.get("/")
def index():
    return send_file(Path(__file__).with_name("index.html"))


@app.post("/analyze")
def analyze():
    data = request.get_json(silent=True)
    text = data.get("text") if isinstance(data, dict) else None
    text = text.strip() if isinstance(text, str) else ""
    if not text:
        return jsonify(error="Paste a message first."), 400
    if len(text) > 2000:
        return jsonify(error="Message too long (max 2000 characters)."), 400
    res = check(text)
    links = check_links(text)
    if res.pop("hidden"):
        links.insert(0, dict(link="disguised words", reason="Letters are hidden or swapped to get past filters", strong=True))
    return jsonify(dict(res, links=links, notice=notice(text, res["parts"])))


if __name__ == "__main__":
    print("Ready. Open http://127.0.0.1:5000 in your browser. Press Ctrl+C here to stop.", flush=True)
    if "--phone" in sys.argv:   # let a phone on the same Wi-Fi open the page
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))   # picks the Wi-Fi address; sends nothing
        print(f"On your phone (same Wi-Fi), open:  http://{s.getsockname()[0]}:5000")
        app.run(host="0.0.0.0", port=5000)
    else:
        app.run(port=5000)
