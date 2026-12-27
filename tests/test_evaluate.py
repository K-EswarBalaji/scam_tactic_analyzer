import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sta.evaluate import false_alarms, phrase_f1, report, scam_f1, tactic_scores  # noqa: E402

G = [dict(id="a", text="pay now please", language="en", verdict="scam", tactics=["URGENCY", "PAYMENT_REQUEST"],
          spans=[dict(start=0, end=3, tactic="PAYMENT_REQUEST"), dict(start=4, end=7, tactic="URGENCY")]),
     dict(id="b", text="hello there", language="hinglish", verdict="benign", tactics=[], spans=[])]


def test_perfect_prediction_scores_one():
    r = report(G, G)["all"]
    assert r["macro_f1"] == 1 and r["scam_f1"] == 1 and r["phrase_f1"] == 1


def test_partial():
    pred = [dict(id="a", verdict="scam", tactics=["URGENCY"], spans=[dict(start=4, end=14, tactic="URGENCY")]),
            dict(id="b", verdict="scam", tactics=["URGENCY"])]
    ts = tactic_scores(G, pred)
    assert ts["URGENCY"]["p"] == 0.5 and ts["URGENCY"]["r"] == 1
    assert ts["PAYMENT_REQUEST"]["f1"] == 0
    assert abs(ts["macro_f1"] - (2 / 3) / 2) < 1e-9      # only tactics present in gold are averaged
    assert abs(scam_f1(G, pred) - 2 / 3) < 1e-9
    # gold words: pay/P, now/U; predicted: now/U, please/U -> tp 1, fp 1, fn 1
    assert abs(phrase_f1(G, pred) - 0.5) < 1e-9


def test_false_alarms():
    gold = G + [dict(id="c", text="your OTP is 1234, do not share", language="en", verdict="benign", tactics=["CRED_REQUEST"]),
                dict(id="d", text="maybe", language="en", verdict="unsure", tactics=[])]
    pred = [dict(id=i, verdict=v, tactics=[]) for i, v in (("a", "scam"), ("b", "benign"), ("c", "scam"), ("d", "scam"))]
    assert false_alarms(gold, pred) == (0.5, 1.0)     # b ok, c false alarm (hard); unsure d not counted


def test_no_spans_gives_no_phrase_score():
    assert phrase_f1(G, [dict(id="a", verdict="scam", tactics=[]), dict(id="b", verdict="benign", tactics=[])]) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
