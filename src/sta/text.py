"""Text helpers: script detection, rough language ID for romanized code-mixed text,
a normalisation key for de-duplication, and an India-context check.

The language ID is a lexicon heuristic, good enough to sort a candidate pool.
Final language labels are set by annotators.
"""
import re
import unicodedata

# ---------------------------------------------------------------- scripts
_RANGES = {
    "devanagari": (0x0900, 0x097F),
    "bengali": (0x0980, 0x09FF),
    "gurmukhi": (0x0A00, 0x0A7F),
    "gujarati": (0x0A80, 0x0AFF),
    "tamil": (0x0B80, 0x0BFF),
    "telugu": (0x0C00, 0x0C7F),
    "kannada": (0x0C80, 0x0CFF),
    "malayalam": (0x0D00, 0x0D7F),
    "arabic": (0x0600, 0x06FF),
}


def script_of(text: str) -> str:
    """Dominant script: latin | devanagari | tamil | telugu | ... | mixed | none."""
    counts = {"latin": 0}
    for ch in text:
        if not ch.isalpha():
            continue
        cp = ord(ch)
        if ch.isascii():
            counts["latin"] += 1
            continue
        for name, (lo, hi) in _RANGES.items():
            if lo <= cp <= hi:
                counts[name] = counts.get(name, 0) + 1
                break
        else:
            if unicodedata.name(ch, "").startswith("LATIN"):
                counts["latin"] += 1
            else:
                counts["other"] = counts.get("other", 0) + 1
    total = sum(counts.values())
    if total == 0:
        return "none"
    top, n = max(counts.items(), key=lambda kv: kv[1])
    second = sorted(counts.values(), reverse=True)[1] if len(counts) > 1 else 0
    if second / total >= 0.2:
        return "mixed"
    return top


# ---------------------------------------------------------------- romanized language ID
HINGLISH = set("""
hai hain hoga hogi hoge tha thi ka ki ke ko mein aap aapka aapki aapke apka apki apke appko aapko
tum tumhara tera mera meri kya kyun kyon nahi nahin nhi karo kare karein karen kijiye kariye karna karke
jaldi turant abhi jayega jayegi jaega gaya gayi raha rahi rahe diya diye liya liye sirf bhi aur yeh
woh bhai yaar paisa paise rupaye milega milegi milenge jeeta jeete inaam inam khata bolo bhejo
bhej dekho chahiye sakte sakta sakti humare hamare apna apni apne wala wali wale aaj raat ghante
baje lagega dijiye dena hoti hota warna varna hosakta
""".split())
# Removed on purpose because they are also common English/other words:
# the me ho par pe ye ya hum kal din bol mat band lie se
TAMIL = set("""
unga ungal ungaluku ungalukku ungaloda ungalodu neenga naan enna ennoda illa illai illana irukku iruku
irukkum irukum pannunga pannanum panna pannu pannitu pannalam aagum aagidum aagiruchu aagiruku aagirukku
vandhu vanthu varum sollunga udane udanadiyaga ippo innaiku innikku naalaiku mattum romba konjam kudunga
anuppunga anupunga panam kaasu theriyum vendam venum seiyunga seiyavum seiya pannala vaanga ponga
""".split())
TELUGU = set("""
mee meeru meeku mimmalni nenu naaku cheyandi cheyyandi chesi cheyali chesukondi chesthe avutundi avtundi
aipotundi aindi ayindi undi unnayi ledu levu kaadu nundi andi garu enti ippudu ventane pampandi
pampu cheppu cheppandi cheppaku vachindi vastundi avvalsundi eeroju repu dabbulu dabbu kotha ivvandi
kavali kavalante chusukondi chudandi raavali
""".split())
ENGLISH = set("""
the your you is are to and for of a an in on this that with please account click now will be has have
your our we us dear customer bank verify update payment received sent call link today
""".split())

_TOKEN = re.compile(r"[a-z]+")


def romanized_language(text: str) -> tuple[str, dict]:
    """Guess en | hinglish | ta_en | te_en | other for Latin-script text.

    Counts DISTINCT marker words per language. A message needs 2+ distinct markers
    (or 1 marker in a very short, non-English-looking message), and a message that is
    mostly English words needs 3+ markers before it is called code-mixed."""
    toks = _TOKEN.findall(text.lower())
    if not toks:
        return "other", {}
    uniq = set(toks)
    hits = {"hinglish": len(uniq & HINGLISH), "ta_en": len(uniq & TAMIL), "te_en": len(uniq & TELUGU)}
    en_ratio = sum(t in ENGLISH for t in toks) / len(toks)
    best, n = max(hits.items(), key=lambda kv: kv[1])
    if n >= 3 or (n == 2 and en_ratio <= 0.35) or (n == 1 and len(toks) <= 5 and en_ratio < 0.2):
        return best, hits
    if en_ratio >= 0.08:
        return "en", hits
    return "other", hits


def detect_language(text: str) -> str:
    sc = script_of(text)
    if sc == "devanagari":
        return "hi"
    if sc == "tamil":
        return "ta"
    if sc == "telugu":
        return "te"
    if sc == "mixed":
        # e.g. Hindi words in Devanagari + English words: treat as Hinglish-in-script
        return "hi" if re.search(r"[ऀ-ॿ]", text) else "other"
    if sc == "latin":
        return romanized_language(text)[0]
    return "other"


# ---------------------------------------------------------------- de-duplication key
_URL = re.compile(r"(https?://\S+|www\.\S+|\b[\w-]+\.(?:com|in|co|ly|me|org|net|info|xyz|top|site|online)\b\S*)", re.I)
_PLACEHOLDER = re.compile(r"<[A-Z_]+>|\[[A-Za-z _]+\]|\{[A-Za-z_]+\}")
_NUM = re.compile(r"\d+")


def dedup_key(text: str) -> str:
    """Lower-case, URLs/numbers/placeholders collapsed, punctuation removed.
    Messages that differ only in a link, amount or name get the same key."""
    t = text.lower()
    t = _URL.sub(" url ", t)
    t = _PLACEHOLDER.sub(" ph ", t)
    t = _NUM.sub(" 0 ", t)
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------- India context
INDIA = re.compile(
    r"\b(SBI|YONO|HDFC|ICICI|Axis\s?Bank|Kotak|PNB|Canara|Bank of Baroda|Paytm|PhonePe|GPay|Google Pay|BHIM|UPI|"
    r"Aadhaar|Aadhar|PAN\s?card|KYC|India\s?Post|Speed\s?Post|Airtel|Jio|BSNL|Vodafone\s?Idea|Flipkart|Myntra|"
    r"Swiggy|Zomato|IRCTC|EPFO|UIDAI|TRAI|RBI|CBI|NPCI|e-?challan|challan|BESCOM|MSEB|Mahadiscom|lakh|crore|"
    r"Rs\.?|INR)\b|₹",
    re.I,
)


def india_context(text: str) -> bool:
    return bool(INDIA.search(text))


def clean_text(text) -> str:
    if text is None or (isinstance(text, float) and text != text):
        return ""
    t = str(text).replace("\r", " ").replace("​", "")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{2,}", "\n", t)).strip()


# ---------------------------------------------------------------- disguised words
_HIDDEN = "\u200b\u200c\u200d\u2060\ufeff\u00ad"   # invisible characters
_TWINS = str.maketrans("аеорсухіѕјһԁАВЕКМНОРСТХІЅЈαορνιΑΒΕΗΙΚΜΝΟΡΤΧ", "aeopcyxisjhdABEKMHOPCTXISJaopviABEHIKMNOPTX")   # Cyrillic, Greek
_LEET = str.maketrans("013457@$", "oieastas")
# Only words scammers have a reason to hide: "0TP" is read as "OTP", but "A1", "4G" or "XX1234" stay as they are.
_BAIT = set("""account acc block blocked suspended suspend otp pin upi kyc sbi hdfc icici axis kotak rbi bank card password
verify verification update urgent immediately today tonight now click link call pay payment send share transfer money cash
refund reward prize lottery winner won win gift free loan offer invest profit earn job customer dear your will aadhaar
paytm phonepe gpay amazon police arrest whatsapp telegram install download app khata band turant abhi bhejo paisa""".split())
_SPACED = re.compile(r"(?<![A-Za-z0-9])[A-Za-z](?:([ .\-_*])[A-Za-z])(?:\1[A-Za-z])+(?![A-Za-z0-9])")
_LATIN = re.compile(r"[A-Za-z]")


def undisguise(text: str) -> tuple[str, list, bool]:
    """(plain text, position of each of its characters in the original, was something hidden on purpose).

    Undoes the tricks that hide words from filters: invisible characters (b|locked), look-alike letters from other
    alphabets, digits for letters (bl0cked) and spaced-out words (O T P). Fancy letters become normal ones, but that
    alone is not called hiding: people use them for style."""
    chars, pos, hidden = [], [], False
    for i, ch in enumerate(text):
        if ch in _HIDDEN:   # normal inside emoji and Indian scripts, a trick between English letters
            if 0 < i < len(text) - 1 and _LATIN.match(text[i - 1]) and _LATIN.match(text[i + 1]):
                hidden = True
                continue
        elif ord(ch) > 0x2000:
            new = unicodedata.normalize("NFKC", ch)
            if new != ch and new.isascii() and new.isalnum():
                chars += new
                pos += [i] * len(new)
                continue
        chars.append(ch)
        pos.append(i)
    plain = "".join(chars)

    def word(m):
        nonlocal hidden
        w = m.group()
        new = w.translate(_TWINS)
        if new != w and new.isascii() and _LATIN.search(w):   # English letters mixed with look-alikes
            hidden = True
            w = new
        new = w.translate(_LEET)
        if new != w and new.lower() in _BAIT and _LATIN.search(w):
            hidden = True
            w = new.upper() if w.isupper() else new
        return w
    plain = re.sub(r"[\w@$]+", word, plain)   # same length, so pos stays valid

    out, back, k = [], [], 0
    for m in _SPACED.finditer(plain):
        joined = re.sub(r"[^A-Za-z]", "", m.group())
        if joined.lower() not in _BAIT:   # initials such as "A P J" are left alone
            continue
        # "S.B.I." is a normal way to write an abbreviation; "O T P" or "b l o c k e d" is not
        hidden = hidden or m.group(1) != "."
        out.append(plain[k:m.start()] + joined)
        back += pos[k:m.start()] + [pos[j] for j in range(m.start(), m.end()) if plain[j].isalpha()]
        k = m.end()
    return "".join(out) + plain[k:], back + pos[k:], hidden
