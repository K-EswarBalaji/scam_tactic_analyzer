"""Run:  python -m pytest tests   (or:  python tests/test_text.py)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sta.tactics import from_free_text, from_list, IMC_LURES  # noqa: E402
from sta.text import dedup_key, romanized_language, script_of, undisguise  # noqa: E402

LANG_CASES = {
    "Aapka SBI account aaj raat block ho jayega, turant KYC update karein": "hinglish",
    "Unga HDFC account block aagidum, KYC update pannunga udane": "ta_en",
    "Mee account block avutundi, ventane KYC update cheyandi": "te_en",
    "Amma, nenu ni koduku. Na phone padipoyindi, idi kotha number. Urgent ga 5000 pampu": "te_en",
    "Sir appko paise transfer check how it is possible Sir hosakta": "hinglish",
    "Bhai paise bhejo jaldi": "hinglish",
    # English messages that once fooled the lexicon ('the', 'me', 'ho', 'emi')
    "Oh ho. this the first time u use these type of words": "en",
    "I'm at Woolworths and brought the wrong card with me. Can you please send me $350": "en",
    "Dear Sir/Madam an amount of INR 6017 for your loan EMI is due": "en",
}


def test_romanized_language():
    for text, want in LANG_CASES.items():
        assert romanized_language(text)[0] == want, text


def test_script():
    assert script_of("Your OTP is 1234") == "latin"
    assert script_of("आपका खाता बंद हो जाएगा") == "devanagari"
    assert script_of("உங்கள் கணக்கு") == "tamil"


def test_dedup_key_ignores_links_and_numbers():
    a = "Your SBI a/c will be blocked today. Update KYC: http://bit.ly/abc123 call 9876543210"
    b = "Your SBI A/C will be blocked today!! Update KYC: www.sbi-kyc.in call 9123456780"
    assert dedup_key(a) == dedup_key(b)


def test_tactic_mapping():
    assert from_list(["time/urgency", "authority"], IMC_LURES) == ["URGENCY", "AUTHORITY"]
    got = from_free_text("Account-block threat; countdown urgency; link-based verification")
    assert {"URGENCY", "THREAT", "LINK_OR_APP"} <= set(got)


def test_undisguise():
    for t, want in [("blo\u200bcked", "blocked"), ("Share O T P now", "Share OTP now"), ("Y0ur SB1 acc0unt bl0cked", "Your SBI account blocked"),
                    ("b l o c k e d", "blocked"), ("\u0430\u0441\u0441ount", "account")]:
        plain, pos, hidden = undisguise(t)
        assert plain == want and hidden and len(pos) == len(plain), (t, plain)
        assert t[pos[0]] == t[0] and t[pos[-1]] == t[-1]
    for t in ["A P J Kalam", "4G plan, XX1234, 5 to 10", "I a m ok", "S.B.I branch", "\u0c28\u0c47\u0c28\u0c41\u200c \U0001f468\u200d\U0001f469", "\u041f\u0440\u0438\u0432\u0435\u0442", ""]:
        assert not undisguise(t)[2], t


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
