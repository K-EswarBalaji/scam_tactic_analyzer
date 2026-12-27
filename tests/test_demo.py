"""Tests for the demo server. Needs the trained model in results/model_xlmr-all/ (loads in ~10 s)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demo"))
from app import app, info, tok  # noqa: E402

client = app.test_client()
SCAM = "Your SBI account will be blocked today. Share your OTP and pay Rs 500 at http://sbi-kyc-update.in now."
CHAT = "Hi, thanks for coming to the family function yesterday. We all enjoyed the food and the music very much. "


def ask(text):
    return client.post("/analyze", json={"text": text})


def test_bad_input_gives_400_not_a_crash():
    for body in ({"text": 123}, {"text": None}, {}, [1], "x", {"text": "  "}, {"text": "a" * 2001}):
        assert client.post("/analyze", json=body).status_code == 400, body
    assert client.post("/analyze", data="not json").status_code == 400


def test_scam_is_found_anywhere_in_a_long_message():
    for text in (CHAT * 7 + SCAM, SCAM + CHAT * 7, CHAT * 6 + SCAM + CHAT * 6):
        r = ask(text).json
        assert r["parts"] > 1 and r["scam_prob"] > 0.5 and "CRED_REQUEST" in r["tactics"], (len(text), r["scam_prob"])
        for s in r["spans"]:
            assert text[s["start"]:s["end"]] == s["text"]
    r = ask(CHAT * 12).json
    assert r["scam_prob"] < 0.5, "a long friendly message must stay safe"


def test_parts_never_get_cut_by_the_model():
    from app import parts
    text = (CHAT + SCAM + " 🎉 ") * 8
    cuts = parts(text)
    assert cuts[0][0] == 0 and cuts[-1][1] >= len(text.rstrip())
    assert all(b[0] <= a[1] for a, b in zip(cuts, cuts[1:]))
    assert all(len(tok(text[a:b])["input_ids"]) <= info["max_len"] for a, b in cuts)


def test_phrases_are_whole_words():
    text = "Congratulations bhai! Aapne 25 lakh ki lottery jeeti hai. Prize lene ke liye 5000 processing fee is UPI pe bhejo."
    for s in ask(text).json["spans"]:
        a, b = s["start"], s["end"]
        assert text[a:b] == s["text"]
        assert not (a and text[a - 1].isalnum() and text[a].isalnum()), s
        assert not (b < len(text) and text[b - 1].isalnum() and text[b].isalnum()), s


def test_screenshot_reader_files_are_served():
    for f in ("tesseract.min.js", "worker.min.js", "tesseract-core-simd-lstm.wasm.js", "tesseract-core-lstm.wasm.js", "eng.traineddata.gz"):
        assert client.get(f"/ocr/{f}").status_code == 200, f
    assert client.get("/ocr/../app.py").status_code == 404


def test_notices():
    assert "English" in ask("आपका खाता आज बंद हो जाएगा, तुरंत OTP भेजें").json["notice"]
    assert "short" in ask("hi").json["notice"]
    assert ask("🎉🎉 " + SCAM).json["notice"] == ""


def test_disguised_words_are_read_and_marked():
    for text in ("Y0ur SB1 acc0unt will be bl0cked t0day. Share 0TP n0w", "Your S B I a c c o u n t will be b l o c k e d today. Share O T P now",
                 "Your SBI account will be blo\u200bcked to\u200bday. Sh\u200bare O\u200bTP now"):
        r = ask(text).json
        assert r["scam_prob"] > 0.9 and r["links"][0]["link"] == "disguised words", (text, r["scam_prob"])
        for s in r["spans"]:
            assert text[s["start"]:s["end"]] == s["text"]
        assert "CRED_REQUEST" in r["tactics"]


def test_short_request_gets_a_warning():
    assert "short" in ask("Share your OTP").json["notice"]


def test_page_uses_nothing_from_other_sites():
    r = client.get("/")
    page = r.get_data(as_text=True)
    assert "googleapis" not in page and "default-src 'self'" in r.headers["Content-Security-Policy"]
    for f in ("plex-sans.woff2", "plex-mono-400.woff2", "plex-mono-500.woff2"):
        assert client.get(f"/fonts/{f}").status_code == 200, f
    assert client.get("/fonts/../app.py").status_code == 404
    assert client.post("/analyze", json={"text": "a" * 70000}).status_code == 413


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
