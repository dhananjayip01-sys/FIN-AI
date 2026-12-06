"""Bounded, privacy-conscious serialization of reconciliation results."""
from __future__ import annotations
import pandas as pd

SENSITIVE_KEY_PARTS = ("account", "ifsc", "iban", "swift", "email", "phone", "mobile", "address", "pan", "aadhaar", "gstin", "tax id", "password")

def _redact(record):
    safe = {}
    for key, value in record.items():
        key_text = str(key).lower()
        if any(part in key_text for part in SENSITIVE_KEY_PARTS):
            safe[key] = "[REDACTED]"
        elif isinstance(value, dict):
            safe[key] = _redact(value)
        else:
            safe[key] = value
    return safe

def _frame_records(value, limit=40):
    if isinstance(value,pd.DataFrame):
        frame=value.head(limit).copy().astype(object).where(pd.notna(value.head(limit)),None)
        records=frame.to_dict(orient="records")
    elif isinstance(value,list):
        records=value[:limit]
    else:
        records=[]
    return [_redact(item) if isinstance(item,dict) else item for item in records]

def compact_result(module_name,result):
    if module_name=="Bank":
        keys=["matched","manual_review","bank_only","gl_only"]
    else:
        keys=["matched","review","statement_only","ledger_only"]
    return {key:_frame_records(result.get(key)) for key in keys}
