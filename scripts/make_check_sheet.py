"""All 200 test messages in one Excel sheet, for a fast check outside Label Studio.

Usage:  python scripts/make_check_sheet.py   -> annotation/pilot/check_test_200.xlsx
The checker fills the yellow columns; empty = "the AI label is right".
"""
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_ai_labels import CODE, VERDICT  # noqa: E402

LANG = dict(en="English", hinglish="Hinglish", ta_en="Tamil-English", te_en="Telugu-English")


def main():
    recs = {json.loads(x)["id"]: json.loads(x) for x in (ROOT / "annotation/pilot/pilot_ai_labels.jsonl").read_text("utf-8").splitlines()}
    codes = {}
    for line in (ROOT / "annotation/ai_labels/pilot.txt").read_text("utf-8").splitlines():
        if line:
            codes[line[:4]] = line[5:]
    assert len(codes) == len(recs) == 200

    wb = Workbook()
    help_ = wb.active
    help_.title = "How to fill"
    rows = [
        ["How to check (takes about 2-3 hours; save often)"],
        [],
        ["1. Read the Message. Decide the verdict yourself BEFORE reading my labels."],
        ["2. Compare with 'AI verdict' and 'AI tactics'. If all correct: leave 'Your verdict' and 'Your tactics' EMPTY."],
        ["3. Verdict wrong: pick the right one in 'Your verdict' (dropdown)."],
        ["4. Any tactic or phrase wrong or missing: copy 'AI code' into 'Your tactics' and fix it there."],
        ["   The code is:  letter:phrase;phrase|letter:phrase      Phrases must be copied EXACTLY from the message."],
        ["   Example:  U:abhi;24 ghante mein|T:account band ho jayega|L:<URL>"],
        ["   No tactic at all: type  none"],
        ["5. Always pick 'Confidence' (high / medium / low)."],
        ["6. Cannot read the language: confidence low, Note = cannot read."],
        [],
        ["Letter", "Tactic"],
        *[[k, v] for k, v in CODE.items()],
        [],
        ["Rules: Annotation Guidelines v0.1"],
        ["Do not open links or call numbers in the messages."],
    ]
    for r in rows:
        help_.append(r)
    help_["A1"].font = Font(bold=True, size=14)
    help_.column_dimensions["A"].width = 12
    help_.column_dimensions["B"].width = 100

    ws = wb.create_sheet("Check 200")
    head = ["ID", "Language", "Message", "AI verdict", "AI tactics", "AI code",
            "Your verdict", "Your tactics", "Confidence", "Note"]
    ws.append(head)
    for pid, code in codes.items():
        r = recs[pid]
        readable = "\n".join(f"{CODE[p[0]]}: " + " / ".join(p[2:].split(";")) for p in code.split("|")[1:]) or "(none)"
        ws.append([pid, LANG[r["language"]], r["text"], VERDICT[code[0]], readable, code[2:] if "|" in code else "", None, None, None, None])

    widths = dict(A=7, B=13, C=70, D=12, E=45, F=30, G=14, H=40, I=12, J=25)
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    yellow = PatternFill("solid", fgColor="FFF2CC")
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in row[6:]:
            c.fill = yellow
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:J{ws.max_row}"
    for rng, opts in ((f"G2:G{ws.max_row}", "scam,promotional,benign,unsure"), (f"I2:I{ws.max_row}", "high,medium,low")):
        dv = DataValidation(type="list", formula1=f'"{opts}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(rng)
    wb.active = 1
    out = ROOT / "annotation/pilot/check_test_200.xlsx"
    wb.save(out)
    print(ws.max_row - 1, "messages ->", out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
