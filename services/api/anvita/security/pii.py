"""PII detection and redaction for logs, audit metadata and outbound LLM context.

Covers Indian identifiers (Aadhaar, PAN, GSTIN, IFSC, UPI) plus email, phone and payment cards (Luhn-checked).
"""

import re

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("GSTIN", re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){12,18}\d\b")),
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b")),
    ("IFSC", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")),
    ("UPI", re.compile(r"\b[\w.-]{2,}@(?:ok\w+|ybl|paytm|upi|ibl|axl|apl)\b", re.I)),
    ("PHONE", re.compile(r"(?:\+?91[ -]?)?\b[6-9]\d{4}[ -]?\d{5}\b")),
]


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


_VD = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
       [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_VP = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],
       [4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]


def _verhoeff(digits: str) -> bool:
    """Aadhaar numbers carry a Verhoeff check digit; this filters out random 12-digit numbers."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _VD[c][_VP[i % 8][int(ch)]]
    return c == 0


_CHECKS = {"CARD": _luhn, "AADHAAR": _verhoeff}


def find_pii(text: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for label, pat in PATTERNS:
        for m in pat.finditer(text):
            value = m.group(0)
            check = _CHECKS.get(label)
            if check and not check(re.sub(r"\D", "", value)):
                continue
            found.append((label, value))
    return found


def redact(text: str) -> str:
    out = text
    for label, pat in PATTERNS:
        check = _CHECKS.get(label)
        if check:
            out = pat.sub(lambda m, c=check, lb=label: f"[{lb}]" if c(re.sub(r"\D", "", m.group(0))) else m.group(0), out)
        else:
            out = pat.sub(f"[{label}]", out)
    return out
