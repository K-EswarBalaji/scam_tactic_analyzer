"""Main model: one encoder (XLM-R; MuRIL was tried and failed) with two heads.
  - message head: 10 tactics + "is scam" (sigmoid each, so several tactics can be on at once)
  - word head: for every token, which tactics it is evidence for -> the highlighted phrases
Loss = message BCE + word BCE. Evidence is only kept for tactics the message head predicts.

Run on a GPU (Kaggle or Colab), from the unzipped bundle folder:
  python scripts/train_tactic_model.py --model google/muril-base-cased --seeds 1 2 3
  python scripts/train_tactic_model.py --model xlm-roberta-base --seeds 1 2 3
Writes results/pred_<name>_s<seed>.jsonl and results/<name>.json (scores, mean over seeds).
"""
import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from transformers import AutoConfig, AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta.evaluate import report  # noqa: E402
from sta.tactics import TACTICS  # noqa: E402

K = len(TACTICS)


def load(path):
    return [json.loads(x) for x in (ROOT / path).read_text("utf-8").split("\n") if x]   # splitlines() also cuts at hidden breaks inside a message


class TacticModel(nn.Module):
    def __init__(self, name, config=None):
        """name: encoder to download and fine-tune. config: build it empty instead, when trained weights are loaded next."""
        super().__init__()
        self.enc = AutoModel.from_config(config) if config else AutoModel.from_pretrained(name)
        h = self.enc.config.hidden_size
        self.drop = nn.Dropout(0.1)
        self.msg = nn.Linear(h, K + 1)   # last output = scam
        self.word = nn.Linear(h, K)

    def forward(self, ids, mask):
        x = self.drop(self.enc(input_ids=ids, attention_mask=mask).last_hidden_state)
        return self.msg(x[:, 0]), self.word(x)


def encode(tok, recs, max_len):
    enc = tok([r["text"] for r in recs], truncation=True, max_length=max_len, padding=True,
              return_offsets_mapping=True, return_tensors="pt")
    msg = torch.tensor([[t in r.get("tactics", []) for t in TACTICS] + [r.get("verdict") == "scam"] for r in recs]).float()
    word = torch.zeros(len(recs), enc.input_ids.shape[1], K)
    for i, r in enumerate(recs):
        for j, (a, b) in enumerate(enc.offset_mapping[i].tolist()):
            for s in r.get("spans", []):
                if b > a and a < s["end"] and b > s["start"]:
                    word[i, j, TACTICS.index(s["tactic"])] = 1
    return enc, msg, word


def recase(text, rng):
    """Training only: show some messages in UPPER or lower case (same length, so spans stay valid)."""
    x = rng.random()
    new = text.upper() if x < 0.1 else text.lower() if x < 0.25 else text
    return new if len(new) == len(text) else text


def unshout(text):
    """ALL-CAPS messages confuse the cased model (robustness test: -24 F1), so read them in lower case."""
    letters = [c for c in text if c.isalpha()]
    low = text.lower()
    if letters and sum(c.isupper() for c in letters) > 0.7 * len(letters) and len(low) == len(text):
        return low
    return text


def predict(model, tok, recs, max_len, device, bs=32):
    model.eval()
    out = []
    with torch.no_grad():
        for k in range(0, len(recs), bs):
            batch = recs[k:k + bs]
            enc, _, _ = encode(tok, [dict(r, text=unshout(r["text"])) for r in batch], max_len)
            m, w = model(enc.input_ids.to(device), enc.attention_mask.to(device))
            m, w = torch.sigmoid(m).cpu(), torch.sigmoid(w).cpu()
            for i, r in enumerate(batch):
                scam = m[i, K] > 0.5
                tactics = [t for c, t in enumerate(TACTICS) if m[i, c] > 0.5]
                if not scam:   # guideline: AUTHORITY is only labelled on scam messages
                    tactics = [t for t in tactics if t != "AUTHORITY"]
                spans = []
                for c, t in enumerate(TACTICS):
                    if t not in tactics:
                        continue
                    for j, (a, b) in enumerate(enc.offset_mapping[i].tolist()):
                        if b > a and w[i, j, c] > 0.5:
                            if spans and spans[-1]["tactic"] == t and a - spans[-1]["end"] <= 1:
                                spans[-1]["end"] = b          # merge neighbouring tokens into one phrase
                            else:
                                spans.append(dict(start=a, end=b, tactic=t))
                for s in spans:
                    s["text"] = r["text"][s["start"]:s["end"]]
                out.append(dict(id=r["id"], verdict="scam" if scam else "benign", scam_prob=round(float(m[i, K]), 3),
                                tactics=tactics, spans=spans))
    return out


def parts(tok, text, max_len, size):
    """(start, end) character ranges that cover the text. The model reads only max_len tokens, so a longer message
    is cut into overlapping parts; otherwise a scam hidden after a friendly opening is never read."""
    off = tok(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
    if len(off) <= max_len - 2:
        return [(0, len(text))]
    starts = list(range(0, len(off) - size, size // 2)) + [len(off) - size]
    return [(off[i][0], off[i + size - 1][1]) for i in starts]


def part_size(max_len):
    """128: 40 tokens, about one SMS (found 23 of 24 hidden scams; 110 tokens found 19). Longer models read bigger parts."""
    return 40 if max_len <= 128 else max_len - 56


def long_report(model, tok, recs, max_len, device):
    """Long messages, read in parts like the website: how many of each kind get a scam score of 0.5 or more."""
    jobs = [dict(id=i, text=r["text"][a:b]) for i, r in enumerate(recs) for a, b in parts(tok, r["text"], max_len, part_size(max_len))]
    jobs.sort(key=lambda j: len(j["text"]))
    score = [0.0] * len(recs)
    for p in predict(model, tok, jobs, max_len, device):
        score[p["id"]] = max(score[p["id"]], p["scam_prob"])
    out = {}
    for r, s in zip(recs, score):
        for key in (f"{r['split']} {r['kind']}", *([f"{r['split']} genuine, real"] if r["kind"] == "genuine" and r["origin"] == "real" else [])):
            out.setdefault(key, []).append(s >= 0.5)
    return {k: [int(sum(v)), len(v)] for k, v in sorted(out.items())}, score


def join(msgs):
    """Several labelled messages as one long message; labels and phrase positions are carried over."""
    text, spans = "", []
    for m in msgs:
        spans += [dict(s, start=s["start"] + len(text), end=s["end"] + len(text)) for s in m["spans"]]
        text += m["text"] + " "
    return dict(id="joined", text=text[:-1], spans=spans, tactics=sorted({t for m in msgs for t in m["tactics"]}),
                verdict="scam" if any(m["verdict"] == "scam" for m in msgs) else "benign")


def long_examples(long, train, max_len, rng):
    """About 300 extra long examples per epoch, half genuine and half scam (weak = only the scam answer is known)."""
    genuine = [r for r in long if r["verdict"] == "benign"]
    if max_len <= 128:   # this model sees 40-token parts, so show it such parts of long genuine messages
        out = []
        for r in rng.sample(genuine, min(150, len(genuine))):
            w = r["text"].split()
            k = rng.randrange(max(1, len(w) - 30))
            out.append(dict(r, text=" ".join(w[k:k + 30])))
        return out
    scam = [r for r in long if r["verdict"] == "scam"]
    plain, tricky = [r for r in train if r["verdict"] in ("benign", "promotional")], [r for r in train if r["verdict"] == "scam"]
    out = rng.sample(genuine, min(100, len(genuine))) + rng.sample(scam, min(100, len(scam)))
    for i in range(100):
        msgs = rng.sample(plain, rng.randint(3, 5)) + ([rng.choice(tricky)] if i % 2 else [])
        rng.shuffle(msgs)
        out.append(join(msgs))
    return out


def train_one(args, seed, train, dev, test, device, long=(), long_eval=()):
    random.seed(seed), np.random.seed(seed), torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(args.model)
    model = TacticModel(args.model).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    per_epoch = len(train) + (len(long_examples(long, train, args.max_len, random.Random(0))) if long else 0)
    steps = args.epochs * ((per_epoch + args.bs - 1) // args.bs)
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    bce = nn.BCEWithLogitsLoss(reduction="none")
    best, best_state = -1, None
    for ep in range(args.epochs):
        model.train()
        epoch = train + long_examples(long, train, args.max_len, random) if long else train
        random.shuffle(epoch)
        for k in range(0, len(epoch), args.bs):
            batch = [dict(r, text=recase(r["text"], random)) for r in epoch[k:k + args.bs]]
            enc, msg, word = encode(tok, batch, args.max_len)
            mask = enc.attention_mask.to(device)
            m, w = model(enc.input_ids.to(device), mask)
            known = torch.tensor([not r.get("weak") for r in batch], device=device).float()[:, None]   # tactics are labelled
            use = torch.cat([known.expand(-1, K), torch.ones_like(known)], 1)
            wmask = mask * known
            word_loss = (bce(w, word.to(device)).mean(-1) * wmask).sum() / wmask.sum().clamp(min=1)
            loss = (bce(m, msg.to(device)) * use).sum() / use.sum() + word_loss
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(), sched.step(), opt.zero_grad()
            if args.max_steps and k // args.bs >= args.max_steps:
                break
        score = report(dev, predict(model, tok, dev, args.max_len, device))["all"]["macro_f1"]
        print(f"  seed {seed} epoch {ep + 1}: dev macro-F1 {100 * score:.1f}", flush=True)
        if score > best:   # keep the best epoch on the dev split, never on the test set
            best, best_state = score, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    long_res = long_report(model, tok, long_eval, args.max_len, device) if long_eval else None
    return predict(model, tok, test, args.max_len, device), best, best_state, tok, long_res


def save_model(args, seed, dev_score, state, tok):
    """Keep one trained model per encoder for the demo: the seed with the best DEV score."""
    d = ROOT / "results" / f"model_{args.name}"
    d.mkdir(parents=True, exist_ok=True)
    # fp16 halves the download (1 GB -> 530 MB); test scores were identical, load_state_dict casts back to fp32
    torch.save({k: v.half() if v.is_floating_point() else v for k, v in state.items()}, d / "weights.pt")
    tok.save_pretrained(d)
    (d / "info.json").write_text(json.dumps(dict(base=args.model, max_len=args.max_len, part=part_size(args.max_len), tactics=TACTICS,
                                                 seed=seed, dev_macro_f1=dev_score,
                                                 config=AutoConfig.from_pretrained(args.model).to_dict())), "utf-8")   # so the demo needs no download
    print(f"  saved seed {seed} (dev macro-F1 {100 * dev_score:.1f}) to {d}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=128)
    ap.add_argument("--max-steps", type=int, default=0, help="only for a quick smoke test")
    ap.add_argument("--train", default="annotation/train/train_checked.jsonl")
    ap.add_argument("--gold", default="annotation/pilot/test200_gold.jsonl")
    ap.add_argument("--long", help="long messages to add to training (scripts/build_long_sets.py)")
    ap.add_argument("--long-eval", help="long messages to score after training")
    ap.add_argument("--name", help="output name (default: the model name)")
    args = ap.parse_args()
    args.name = args.name or args.model.split("/")[-1]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print("device:", device)
    data, test = load(args.train), load(args.gold)
    assert not {r["text"] for r in data} & {r["text"] for r in test}, "test messages leaked into training"
    long = load(args.long) if args.long else []
    long_eval = load(args.long_eval) if args.long_eval else []
    assert not {r["text"] for r in long} & {r["text"] for r in [*test, *long_eval]}, "long check messages leaked into training"
    random.Random(0).shuffle(data)
    dev, train = data[:100], data[100:]          # fixed dev split for picking the best epoch
    name = args.name
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    runs, keep, long_runs = [], None, []
    for seed in args.seeds:
        pred, dev_score, state, tok, long_res = train_one(args, seed, list(train), dev, test, device, long, long_eval)
        if keep is None or dev_score > keep[1]:
            keep = (seed, dev_score, state, tok)
        (out / f"pred_{name}_s{seed}.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pred), "utf-8")
        runs.append(report(test, pred))
        if long_res:
            long_runs.append(dict(seed=seed, dev_macro_f1=dev_score, counts=long_res[0], scores=dict(zip([r["id"] for r in long_eval], long_res[1]))))
            print(f"seed {seed} long messages called scam:", long_res[0], flush=True)
        print(f"seed {seed} test:", {l: round(100 * v["macro_f1"], 1) for l, v in runs[-1].items()}, flush=True)
    save_model(args, *keep)
    mean = {l: {m: float(np.mean([r[l][m] for r in runs])) if runs[0][l][m] is not None else None
                for m in ("macro_f1", "scam_f1", "phrase_f1", "false_alarm")} for l in runs[0]}
    std = {l: float(np.std([r[l]["macro_f1"] for r in runs])) for l in runs[0]}
    (out / f"{name}.json").write_text(json.dumps(dict(args=vars(args), mean=mean, macro_f1_std=std, runs=runs, long=long_runs), indent=1), "utf-8")
    for l, v in mean.items():
        print(f"{l:9s} macro-F1 {100 * v['macro_f1']:.1f} ± {100 * std[l]:.1f} | scam-F1 {100 * v['scam_f1']:.1f} | "
              f"phrase-F1 {100 * (v['phrase_f1'] or 0):.1f}")


if __name__ == "__main__":
    main()
