"""Link check for the demo: flags links that pretend to be a bank/brand or hide where they go, app files and
phone codes that forward your calls.

Rules only, no internet lookups (the demo never opens a link). Separate from the model, so it
does not change any test score.
"""
import re

# Official domains of brands that scammers copy most in India. Any subdomain of these is fine; the first one is shown
# to the user. Banks moved to .bank.in in 2025 on RBI's order (only real banks can register it); old names still work.
OFFICIAL = {
    "sbi": ["sbi.bank.in", "sbi.co.in", "onlinesbi.sbi", "onlinesbi.com"], "hdfc": ["hdfc.bank.in", "hdfcbank.com"],
    "icici": ["icici.bank.in", "icicibank.com"], "axis": ["axis.bank.in", "axisbank.com"],
    "kotak": ["kotak.bank.in", "kotak.com"], "pnb": ["pnb.bank.in", "pnbindia.in"], "rbi": ["rbi.org.in"],
    "canarabank": ["canarabank.bank.in", "canarabank.com"], "bankofbaroda": ["bankofbaroda.bank.in", "bankofbaroda.in"],
    "indianbank": ["indianbank.bank.in", "indianbank.in"], "idfcfirst": ["idfcfirst.bank.in", "idfcfirstbank.com"],
    "indusind": ["indusind.bank.in", "indusind.com"], "federalbank": ["federal.bank.in", "federalbank.co.in"],
    "parivahan": ["parivahan.gov.in"], "echallan": ["echallan.parivahan.gov.in"], "fastag": ["ihmcl.co.in", "ihmcl.com"],
    "pmkisan": ["pmkisan.gov.in"], "cybercrime": ["cybercrime.gov.in"], "sancharsaathi": ["sancharsaathi.gov.in"],
    "paytm": ["paytm.com"], "phonepe": ["phonepe.com"], "gpay": ["pay.google.com"], "npci": ["npci.org.in"],
    "amazon": ["amazon.in", "amazon.com"], "flipkart": ["flipkart.com", "fkrt.it"], "airtel": ["airtel.in"],
    "jio": ["jio.com", "ajio.com", "jiomart.com"], "bsnl": ["bsnl.co.in"], "irctc": ["irctc.co.in"], "indiapost": ["indiapost.gov.in"],
    "epfo": ["epfindia.gov.in"], "uidai": ["uidai.gov.in"], "aadhaar": ["uidai.gov.in"],
    "incometax": ["incometax.gov.in"], "fedex": ["fedex.com"], "dhl": ["dhl.com"], "whatsapp": ["whatsapp.com", "wa.me"],
}
GOV = (".gov.in", ".nic.in", ".bank.in")   # only real government bodies and banks can register these
SHORTENERS = {"bit.ly", "tinyurl.com", "t.ly", "cutt.ly", "is.gd", "goo.gl", "rb.gy", "shorturl.at", "tiny.cc",
              "ow.ly", "t.co", "rebrand.ly", "s.id", "v.gd"}
CHEAP_TLDS = {"xyz", "top", "site", "click", "online", "live", "icu", "buzz", "info", "shop", "vip", "fun", "rest", "cyou"}
TLDS = CHEAP_TLDS | {"com", "in", "net", "org", "co", "io", "me", "ly", "gl", "gd", "cc", "at", "id", "sbi", "app",
                      "link", "tk", "ml", "ga", "cf", "gq", "biz", "us", "uk", "pw", "ru", "cn"}
# names people write in the message for a brand, besides its key above
ALIAS = {"state bank": "sbi", "google pay": "gpay", "india post": "indiapost", "income tax": "incometax", "amazon pay": "amazon",
         "canara bank": "canarabank", "bank of baroda": "bankofbaroda", "indian bank": "indianbank", "e-challan": "echallan",
         "pm kisan": "pmkisan", "pm-kisan": "pmkisan"}
LOOKS = str.maketrans("013457@$", "oieastas")   # 1cici -> icici, sb1 -> sbi

URL = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#][^\s]*)?|https?://\d{1,3}(?:\.\d{1,3}){3}\S*", re.I)


# *401*number, **21*number: the phone then forwards every call, also calls that read out an OTP (DoT warning, Jan 2024)
FORWARD = re.compile(r"(?<![\w*])\*{1,2}(?:401|21|61|62|67|002|004)\*\+?[\d ]{8,}#?|(?<![\w*])\*401#")


def _near(a, b):
    """True if a and b differ by one edit (typo-squats like hdfcbnk / sbii)."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def check_links(text):
    """List of {link, reason, strong} per suspicious link. strong = clear scam sign (fake brand, bare IP, .apk);
    short links and cheap domains are only a caution, because real promotions use them too."""
    out, seen = [], set()
    low = text.lower()
    out += [dict(link=m.group().strip(), reason="Phone code that sends your calls to someone else", strong=True)
            for m in FORWARD.finditer(text)]
    named = [b for b in OFFICIAL if re.search(r"(?<![a-z])" + b + r"(?![a-z])", low)] + [v for k, v in ALIAS.items() if k in low]
    for m in URL.finditer(text):
        link = m.group().rstrip(".,!?)'\"")
        host = re.split(r"[/?#:]", re.sub(r"^https?://", "", link, flags=re.I))[0].lower()
        before = text[:m.start()].split()[-1] if m.start() and text[m.start() - 1] == "@" else ""
        if "://" in before:   # https://sbi.co.in@evil.com opens evil.com
            out.append(dict(link=before + link, reason=f"Trick address: it really opens {host}", strong=True))
            continue
        if link.lower() in seen:
            continue
        seen.add(link.lower())
        if "." not in host or host.replace(".", "").isdigit() and not link.lower().startswith("http"):
            continue  # "Rs.500" or a plain number, not a link
        if re.fullmatch(r"[\d.]+", host):
            out.append(dict(link=link, reason="Bare number address instead of a website name", strong=True))
            continue
        if link.lower().split("?")[0].endswith(".apk"):   # before the filter below: "Wedding-Invite.apk" has no website
            out.append(dict(link=link, reason="App file from outside the Play Store", strong=True))
            continue
        if not re.match(r"https?://|www\.", link, re.I) and "/" not in link and host.rsplit(".", 1)[-1] not in TLDS:
            continue  # "25th.Pay": a missing space after a full stop, not a link
        if host.startswith("www."):
            host = host[4:]
        if host.startswith("xn--") or ".xn--" in host or not host.isascii():
            out.append(dict(link=link, reason="Uses look-alike letters from another alphabet", strong=True))
            continue
        if host in SHORTENERS and not before:
            out.append(dict(link=link, reason="Short link: it hides the real website", strong=False))
            continue
        official = any(host == d or host.endswith("." + d) for ds in OFFICIAL.values() for d in ds) or host.endswith(GOV)
        if official:
            continue
        words = re.split(r"[.-]", host.translate(LOOKS))
        # short names must start or end a word, so "orbit" is not read as RBI
        brand = next((b for b in OFFICIAL if any(b in w if len(b) >= 5 else w.startswith(b) or w.endswith(b)
                                                 for w in words)), None) or \
            next((b for b in OFFICIAL if len(b) >= 4 and any(_near(w, b) for w in words)), None)
        if brand:
            out.append(dict(link=link, reason=f"Pretends to be {brand.upper()}; the real site is {OFFICIAL[brand][0]}", strong=True))
        elif before:
            continue   # an email address, not a link
        elif named:   # brands also use their own short domains, so this is only a caution
            out.append(dict(link=link, reason=f"Message names {named[0].upper()}, but this link goes to a different website "
                                              f"(the real site is {OFFICIAL[named[0]][0]})", strong=False))
        elif host.rsplit(".", 1)[-1] in CHEAP_TLDS:
            out.append(dict(link=link, reason=f"Cheap .{host.rsplit('.', 1)[-1]} website, often used for scams", strong=False))
    return out
