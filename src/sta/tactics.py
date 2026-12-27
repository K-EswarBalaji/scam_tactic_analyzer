"""Our 10-tactic taxonomy and mappings from each source's own labels.

Mapped labels are WEAK (first-guess) labels: they help pick and pre-sort messages
for annotation and act as baselines. They are never used as gold labels.
"""
import re

TACTICS = [
    "URGENCY", "AUTHORITY", "REWARD", "THREAT", "CRED_REQUEST",
    "PAYMENT_REQUEST", "LINK_OR_APP", "TOO_GOOD_OFFER", "SECRECY", "EMOTIONAL",
]

# IMC 2025 'lure_principles' (comma separated)
IMC_LURES = {
    "time/urgency": ["URGENCY"],
    "authority": ["AUTHORITY"],
    "need and greed": ["REWARD"],
    "kindness": ["EMOTIONAL"],
    # 'herd', 'dishonesty', 'distraction' have no direct equivalent
}

# sidzzz07/scamshield head1_social_engineering keys
SID_HEAD1 = {
    "urgency": ["URGENCY"],
    "fear": ["THREAT"],
    "authority_impersonation": ["AUTHORITY"],
    "reward_bait": ["REWARD"],
    "financial_pressure": ["PAYMENT_REQUEST"],
}

# flowxai/scamguardbench 'tactics'
SCAMGUARD = {
    "urgency_pressure": ["URGENCY"],
    "authority_impersonation": ["AUTHORITY"],
    "credential_phishing": ["CRED_REQUEST"],
    "link_obfuscation": ["LINK_OR_APP"],
    "payment_redirect": ["PAYMENT_REQUEST"],
    "refund_overpayment": ["PAYMENT_REQUEST"],
    "prize_lottery": ["REWARD"],
    "investment_too_good": ["TOO_GOOD_OFFER"],
    "tech_support": ["LINK_OR_APP"],
    "subscription_trap": ["PAYMENT_REQUEST"],
    "courier_customs_fee": ["PAYMENT_REQUEST"],
    "romance_advance_fee": ["EMOTIONAL", "PAYMENT_REQUEST"],
    "family_emergency_impersonation": ["EMOTIONAL"],
}

# IndiaScam-9 'tags'
INDIASCAM = {
    "urgency_or_cutoff_threat": ["URGENCY", "THREAT"],
    "authority_impersonation": ["AUTHORITY"],
    "suspicious_link_or_apk": ["LINK_OR_APP"],
    "upfront_fee_or_upi_trap": ["PAYMENT_REQUEST"],
    "unverified_callback_or_secrecy": ["SECRECY"],
    "credential_otp_harvest": ["CRED_REQUEST"],
}

# Free-text descriptions (Tanglish 'red_flags', ScamShield-IN 'explanation')
_FREE_TEXT = [
    ("URGENCY", r"urgen|immediate|countdown|deadline|time[- ]limit|today|within \d|pressure to act|act now"),
    ("THREAT", r"threat|block|disconnect|suspen|arrest|legal|penalt|fine\b|seiz|fear|freez|cut[- ]?off"),
    ("AUTHORITY", r"imperson|official|authority|police|government|govt|bank\b|rbi|telecom|courier company"),
    ("CRED_REQUEST", r"otp|\bpin\b|cvv|password|card detail|credential|identity data|aadhaar|kyc detail|sensitive"),
    ("PAYMENT_REQUEST", r"\bfee\b|payment|pay\b|transfer|deposit|upi request|collect request|money request|qr"),
    ("LINK_OR_APP", r"link|url|apk|install|app\b|anydesk|remote|call (?:the |this )?number|unknown (?:phone )?number|callback"),
    ("REWARD", r"prize|lottery|reward|cashback|won\b|winning|gift|refund|bonus"),
    ("TOO_GOOD_OFFER", r"job|investment|returns|earn|income|loan offer|too good|part[- ]time"),
    ("SECRECY", r"secre|don'?t tell|do not tell|isolat|confidential"),
    ("EMOTIONAL", r"family|friend|romance|sympathy|emergency|relative|son\b|daughter|mother|father"),
]
_FREE_TEXT = [(t, re.compile(p, re.I)) for t, p in _FREE_TEXT]


def from_free_text(desc) -> list[str]:
    if not isinstance(desc, str) or not desc.strip():
        return []
    return [t for t, rx in _FREE_TEXT if rx.search(desc)]


def from_list(values, mapping) -> list[str]:
    out = []
    for v in values or []:
        for t in mapping.get(str(v).strip().lower(), []):
            if t not in out:
                out.append(t)
    return sorted(out, key=TACTICS.index)


def from_flags(flags: dict, mapping) -> list[str]:
    return from_list([k for k, v in (flags or {}).items() if v], mapping)
