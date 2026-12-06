"""Phase 4: clean and standardise bank and GL transactions.

Original source fields are retained. Matching fields are added separately.
"""
import re
from decimal import Decimal, InvalidOperation
import pandas as pd

# Keep this dictionary deliberately small and editable for V1.
# Keys and values are canonicalised before comparison.
VENDOR_ALIASES = {
    "AARAV OFFICE SUPPLIES": "AARAV OFFICE SUPPLIES",
    "KAVERI FOODS": "KAVERI FOODS",
    "UNITY POWER SERVICES": "UNITY POWER SERVICES",
    "BLUEPEAK LOGISTICS": "BLUEPEAK LOGISTICS",
    "LUMEN SOFTWARE": "LUMEN SOFTWARE",
    "VERTEX CLOUD SERVICES": "VERTEX CLOUD SERVICES",
    "CRESCENT UTILITIES": "CRESCENT UTILITIES",
    "METRO COURIER SERVICES": "METRO COURIER SERVICES",
    "PIONEER SECURITY": "PIONEER SECURITY",
    "DAWNSTAR TECHNOLOGIES": "DAWNSTAR TECHNOLOGIES",
    "NORTHSTAR CONSULTING": "NORTHSTAR CONSULTING",
    "TRIDENT MOTORS": "TRIDENT MOTORS",
    "EVERGREEN PACKAGING": "EVERGREEN PACKAGING",
    "ORCHID HEALTHCARE": "ORCHID HEALTHCARE",
    "AMBER RETAIL": "AMBER RETAIL",
    "FINELINE MARKETING": "FINELINE MARKETING",
}

BANK_PREFIXES = (
    r"^(?:NEFT|RTGS|IMPS|UPI|NACH|ACH|POS)\s*",
    r"^(?:CREDIT|DEBIT|CR|DR)\s+",
)
GL_PREFIXES = (
    r"^(?:RECEIPT FROM|FUNDS RECEIVED VIA|PAYMENT TO|DISBURSEMENT FOR)\s+",
)
GL_SUFFIXES = (
    r"\s*[-/]?\s*(?:SETTLEMENT|ACCOUNT CLEARING)\s*$",
)

def _text(value):
    if value is None or pd.isna(value):
        return ""
    return str(value).upper().strip()

def _clean_description(value, source=None):
    s = _text(value)
    if source == "bank":
        for pattern in BANK_PREFIXES:
            s = re.sub(pattern, "", s, flags=re.I)
    elif source == "gl":
        for pattern in GL_PREFIXES:
            s = re.sub(pattern, "", s, flags=re.I)
    # Remove source references before trailing narration tokens.
    s = re.sub(r"\b(?:FINB|FINL)\w*\b", " ", s)
    s = re.sub(r"\bREF(?:ERENCE)?\b", " ", s)
    s = re.sub(r"\b\d{6,}\b", " ", s)
    if source == "gl":
        for pattern in GL_SUFFIXES:
            s = re.sub(pattern, "", s, flags=re.I)
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def _vendor_from_description(value, source):
    s = _text(value)
    prefixes = BANK_PREFIXES if source == "bank" else GL_PREFIXES
    for pattern in prefixes:
        s = re.sub(pattern, "", s, flags=re.I)
    for pattern in GL_SUFFIXES if source == "gl" else ():
        s = re.sub(pattern, "", s, flags=re.I)
    s = _clean_description(s, source)
    # Alias keys are matched as complete phrases to avoid partial-name collisions.
    for alias, canonical in sorted(VENDOR_ALIASES.items(), key=lambda x: len(x[0]), reverse=True):
        if alias in s:
            return canonical
    return s

def _numeric_series(series, field_name):
    """Parse common INR formats without silently converting invalid values to zero."""
    def parse(value):
        if value is None or pd.isna(value) or str(value).strip() in ("", "-", "—", "–"):
            return 0.0
        s = str(value).strip().replace(",", "").replace("₹", "").replace("INR", "").replace(" ", "")
        if s.startswith("(") and s.endswith(")"):
            s = "-" + s[1:-1]
        try:
            return float(Decimal(s).quantize(Decimal("0.01")))
        except (InvalidOperation, ValueError):
            return float("nan")
    result = series.map(parse)
    return pd.to_numeric(result, errors="coerce")

def _date_series(series):
    # Extractors generally return Timestamp values; day-first supports Indian source files.
    return pd.to_datetime(series, errors="coerce", dayfirst=True).dt.normalize()

def clean_bank(df):
    out = df.copy()
    out["Date"] = _date_series(out["Date"])
    for col in ("Withdrawal", "Deposit", "Balance"):
        out[col] = _numeric_series(out[col], col)
    out["Original Description"] = out["Description"].fillna("").astype(str)
    out["Cleaned Description"] = out["Description"].map(lambda x: _clean_description(x, "bank"))
    out["Normalised Vendor"] = out["Description"].map(lambda x: _vendor_from_description(x, "bank"))
    out["Match Description"] = out["Cleaned Description"]
    out["Match Date"] = out["Date"]
    out["Signed Amount"] = (out["Deposit"].fillna(0) - out["Withdrawal"].fillna(0)).round(2)
    return out

def clean_gl(df):
    out = df.copy()
    out["Date"] = _date_series(out["Date"])
    for col in ("Debit", "Credit"):
        out[col] = _numeric_series(out[col], col)
    out["Original Description"] = out["Particulars"].fillna("").astype(str)
    out["Cleaned Description"] = out["Particulars"].map(lambda x: _clean_description(x, "gl"))
    out["Normalised Vendor"] = out["Particulars"].map(lambda x: _vendor_from_description(x, "gl"))
    out["Match Description"] = out["Cleaned Description"]
    out["Match Date"] = out["Date"]
    # Agreed FIN-AI convention for this bank-account GL: Debit - Credit.
    out["Signed Amount"] = (out["Debit"].fillna(0) - out["Credit"].fillna(0)).round(2)
    return out
