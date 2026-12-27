import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sta.links import check_links  # noqa: E402


def reasons(text):
    return [x["reason"] for x in check_links(text)]


def test_fake_brand_links():
    assert "SBI" in reasons("Update KYC at http://sbi-kyc-update.in now")[0]
    assert "HDFC" in reasons("visit hdfcbnk.com")[0]          # one letter missing
    assert "ICICI" in reasons("login at 1cici-secure.com")[0]  # digit for letter
    assert "AMAZON" in reasons("Claim at amazon-gift.xyz/win")[0]
    assert check_links("http://sbi-kyc.in")[0]["strong"] and not check_links("bit.ly/x1")[0]["strong"]


def test_other_flags():
    assert "Short link" in reasons("click bit.ly/3xYz12")[0]
    assert "App file" in reasons("install https://files.example.com/sbi_rewards.apk")[0]
    assert "App file" in reasons("Download karein: Wedding-Invite.apk aur share karein")[0]   # no website
    assert "Bare number" in reasons("open http://45.12.8.9/login")[0]
    assert "Cheap" in reasons("earn daily at quickjobs.top")[0]
    assert "look-alike letters" in reasons("login at https://sbі.co.in/kyc")[0]          # Cyrillic і
    mismatch = check_links("Your Amazon parcel is on hold, pay at http://quick-parcel-in.com")[0]
    assert "names AMAZON" in mismatch["reason"] and not mismatch["strong"]


def test_at_sign_trick_emails_and_repeats():
    trick = check_links("Login https://sbi.co.in@evil-site.com/kyc")
    assert len(trick) == 1 and trick[0]["strong"] and "evil-site.com" in trick[0]["reason"]
    assert check_links("SBI user, mail help@gmail.com") == []                  # an email is not a link
    assert check_links("mail care@sbi-kyc.in")[0]["strong"]                    # but a fake bank address still counts
    assert len(check_links("http://sbi-kyc.in or http://sbi-kyc.in")) == 1     # same link listed once
    assert check_links("go https://sbi-kyc.in?id=1")[0]["link"].endswith("?id=1")


def test_real_and_harmless_text_is_not_flagged():
    for t in ["Log in at https://www.onlinesbi.sbi or retail.onlinesbi.sbi", "Track it on amazon.in/orders",
              "File at incometax.gov.in today", "Meeting at 9.30pm, bring Rs.500", "orbit.com and taxi rides",
              "Pay via pay.google.com", "Bill due on 25th.Pay now", "Shop at www.ajio.com", "see https://www.onlinesbi.com/security", "Write to care@hdfcbank.com", "Flipkart sale fkrt.it/abc", "WhatsApp us wa.me/919876543210", "e.g. this is fine"]:
        assert check_links(t) == [], (t, check_links(t))


def test_new_bank_addresses_and_newer_scams():
    for t in ["Log in at https://sbi.bank.in", "hdfc.bank.in/offers", "https://canarabank.bank.in", "https://echallan.parivahan.gov.in/index",
              "https://www.bankofbaroda.bank.in", "https://fastag.ihmcl.com", "Dial *121# for balance", "Dial *99# or *567*2#", "5*4*3 = 60"]:
        assert check_links(t) == [], (t, check_links(t))
    assert "sbi.bank.in" in reasons("http://sbi-kyc.in")[0]
    for t in ["http://sbi.bank.in.verify.top", "http://fastag-kyc.top", "http://echallan-pay.in", "http://pmkisan-kyc.site", "http://canarabank-kyc.in"]:
        assert check_links(t)[0]["strong"], t
    for t in ["dial *401*9876543210# now", "dial **21*9876543210#", "Dial *401# then the number"]:
        assert "sends your calls" in reasons(t)[0], t


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
