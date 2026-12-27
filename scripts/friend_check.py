"""A second person labels 50 test messages; this makes the sheet and later measures how often we agree.

python scripts/friend_check.py make      -> annotation/friend/friend_labelling_sheet.xlsx (no answers inside)
python scripts/friend_check.py compare   -> reads the filled sheet from the same folder, prints agreement and kappa
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from sklearn.metrics import cohen_kappa_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta.tactics import TACTICS  # noqa: E402

SHEET = ROOT / "annotation/friend/friend_labelling_sheet.xlsx"
PICK = {"en": 17, "hinglish": 17, "ta_en": 8, "te_en": 8}
NAMES = {"en": "English", "hinglish": "Hinglish", "ta_en": "Tamil-English", "te_en": "Telugu-English"}
VERDICTS = {"Scam": "scam", "Advert": "promotional", "Genuine": "benign", "Not sure": "unsure", "Cannot read": None}
HELP = [   # same rules as the original labels
    ("Urgency", "Pushes the reader to act fast", "now, today, within 24 hours, abhi, udane, ippude"),
    ("Fake authority", "A scam uses the name of a bank, government office, police or big brand. Only for messages you call a scam or not sure", "SBI, RBI, CBI, Amazon"),
    ("Reward", "Says the reader has already won or will receive something", "You won Rs 25 lakh"),
    ("Threat", "Says something bad will happen", "account will be blocked, parcel held at customs"),
    ("Asks for details", "Wants an OTP, PIN, password, KYC or card details", "share the OTP"),
    ("Asks for money", "Wants the reader to pay or send money", "pay Rs 500 fee"),
    ("Link, call or app", "Wants a click, a call, a WhatsApp message or an app install", "click here, call 98..."),
    ("Too-good offer", "An offer that is far too good, not yet won", "earn Rs 5000 daily from home"),
    ("Secrecy", "Asks the reader to keep it secret", "do not tell anyone, kisi ko mat batana"),
    ("Emotional appeal", "Uses love, fear for family, pity or guilt", "Mum, I am in hospital"),
]


def gold():
    return {r["id"]: r for r in map(json.loads, (ROOT / "annotation/pilot/test200_gold.jsonl").read_text("utf-8").splitlines())}


def make():
    if SHEET.exists():
        sys.exit(f"{SHEET} already exists. Move it first, so filled answers are never overwritten.")
    rows, rng = list(gold().values()), random.Random(50)
    pick = [r for lang, n in PICK.items() for r in rng.sample([x for x in rows if x["language"] == lang], n)]
    rng.shuffle(pick)
    wb = Workbook()
    a, m = wb.active, wb.create_sheet("Messages")
    a.title = "Read first"
    bold, head, wrap = Font(bold=True), PatternFill("solid", fgColor="0C2A2A"), Alignment(wrap_text=True, vertical="top")
    for line in ["How to label the messages", "Thank you for helping! It takes about 40 minutes. You can stop and continue later.", "",
                 "1. Open the 'Messages' sheet. Read one message in each row.",
                 "2. Choose the Verdict: Scam, Advert, Genuine, Not sure or Cannot read (if you do not know the language).",
                 "3. For each trick, choose Yes if the message uses it. Leave it empty if not. A message can have many tricks or none.",
                 "4. Use your own opinion. Please do not ask anyone else, and do not use ChatGPT or any other AI tool.",
                 "5. Many of these messages are real scams. Do NOT open any link, call any number or reply to anyone in them.",
                 "6. Marks like <PHONE_NUMBER>, <URL> or <NAMED_ENTITY> stand for a hidden number, link or name.",
                 "7. Save the file and send it back. Please do not share it with others.", ""]:
        a.append([line])
    a.append(["Trick", "When to choose Yes", "Example words"])
    top = a.max_row
    for h in HELP:
        a.append(h)
    a.append([])
    a.append(["If a message only WARNS about scams, the verdict is Genuine, but still mark the tricks it quotes."])
    a["A1"].font = Font(bold=True, size=16)
    for c in a[top]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), head
    for r in range(top + 1, top + 1 + len(HELP)):
        a.cell(r, 1).font = bold
        for c in a[r]:
            c.alignment = wrap
    for col, w in zip("ABC", (24, 70, 48)):
        a.column_dimensions[col].width = w
    m.append(["No.", "ID", "Language", "Message", "Verdict", *[h[0] for h in HELP], "Comment (optional)"])
    for i, r in enumerate(pick, 1):
        m.append([i, r["id"], NAMES[r["language"]], None, None])
        c = m.cell(i + 1, 4)
        c.value, c.data_type = r["text"], "s"   # text only, never a formula
    for c in m[1]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), head, Alignment(wrap_text=True, vertical="center", horizontal="center")
    for row in m.iter_rows(min_row=2):
        for c in row:
            c.alignment = wrap
    for i, w in enumerate([6, 8, 15, 70, 13, *[11] * 10, 26]):
        m.column_dimensions[m.cell(1, i + 1).column_letter].width = w
    m.freeze_panes = "E2"
    last = len(pick) + 1
    for rng_, opts in ((f"E2:E{last}", ",".join(VERDICTS)), (f"F2:O{last}", "Yes")):
        v = DataValidation(type="list", formula1=f'"{opts}"', allow_blank=True, showErrorMessage=True)
        v.add(rng_)
        m.add_data_validation(v)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    wb.save(SHEET)
    print("wrote", SHEET, dict(Counter(r["language"] for r in pick)))


def compare(path=SHEET):
    g, mine, theirs, tm, tt, skipped, diff = gold(), [], [], [], [], 0, []
    for row in load_workbook(path)["Messages"].iter_rows(min_row=2, values_only=True):
        v = VERDICTS.get(str(row[4] or "").strip())
        if not row[1] or v is None:
            skipped += bool(row[1])
            continue
        r = g[row[1]]
        yes = [str(x or "").strip().lower() == "yes" for x in row[5:15]]
        own = [t in r["tactics"] for t in TACTICS]
        mine.append(r["verdict"]), theirs.append(v), tm.append(own), tt.append(yes)
        if v != r["verdict"] or yes != own:
            diff.append((row[1], r["verdict"], v, [t for t, o, y in zip(TACTICS, own, yes) if o != y]))
    if not mine:
        sys.exit("No verdicts filled in yet.")
    k = lambda x, y: "not defined (all answers the same)" if len({*x, *y}) < 2 else f"{cohen_kappa_score(x, y):.2f}"
    s = lambda x: [v == "scam" for v in x]
    print(f"{len(mine)} messages compared, {skipped} empty or 'cannot read'")
    print(f"verdict: same on {sum(a == b for a, b in zip(mine, theirs))}, kappa {k(mine, theirs)}")
    print(f"scam or not: same on {sum(a == b for a, b in zip(s(mine), s(theirs)))}, kappa {k(s(mine), s(theirs))}")
    for i, t in enumerate(TACTICS):
        x, y = [r[i] for r in tm], [r[i] for r in tt]
        print(f"  {t:16s} me {sum(x):2d}, friend {sum(y):2d}, same {sum(a == b for a, b in zip(x, y)):2d}, kappa {k(x, y)}")
    print("different answers (id, mine, friend, tactics that differ):", *diff, sep="\n  ")


if __name__ == "__main__":
    {"make": make, "compare": compare}[sys.argv[1]](*map(Path, sys.argv[2:]))
