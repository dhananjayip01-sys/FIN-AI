"""Transparent, deterministic anomaly screening. Signals are not fraud findings."""
from __future__ import annotations
import pandas as pd
import numpy as np


def _records(df, module_name, side, amount_col, id_col=None):
    out=[]
    if df is None or df.empty or amount_col not in df.columns:
        return out
    amounts=pd.to_numeric(df[amount_col], errors="coerce")
    valid=amounts.dropna()
    if len(valid) < 5:
        return out
    median=float(valid.median())
    mad=float((valid-median).abs().median())
    q1=float(valid.quantile(.25)); q3=float(valid.quantile(.75)); iqr=q3-q1
    robust_limit=median + 3 * 1.4826 * mad if mad else median + 3 * iqr
    lower_limit=median - 3 * 1.4826 * mad if mad else median - 3 * iqr
    for idx, value in amounts.items():
        if pd.isna(value):
            continue
        if value > robust_limit or value < lower_limit:
            row=df.loc[idx]
            ref=str(row.get(id_col, row.get("Source Row", idx+1))) if id_col else str(row.get("Source Row", idx+1))
            out.append({"Module":module_name,"Source":side,"Reference":ref,
                        "Amount":round(float(value),2),"Signal":"Unusual amount compared with this file's distribution",
                        "Method":"Median/MAD or IQR screening","Review Note":"Check source document and business context; this signal is not evidence of error or fraud."})
    # Duplicate-looking records use available business keys, never delete records.
    keys=[c for c in ["Counterparty Key","Document Key","Document Number","Canonical Amount",amount_col] if c in df.columns]
    if len(keys)>=2:
        dup=df.duplicated(keys,keep=False)
        for idx in df.index[dup]:
            row=df.loc[idx]
            out.append({"Module":module_name,"Source":side,
                        "Reference":str(row.get(id_col,row.get("Source Row",idx+1))) if id_col else str(row.get("Source Row",idx+1)),
                        "Amount":round(float(amounts.loc[idx]),2) if pd.notna(amounts.loc[idx]) else None,
                        "Signal":"Potential duplicate based on repeated source fields","Method":"Duplicate-key screening",
                        "Review Note":"Verify whether the repeated records are valid separate transactions."})
    return out


def detect_anomalies(module_name, result, source_frames=None):
    """Return a bounded list of explainable anomaly signals for the selected module."""
    signals=[]
    if module_name == "Bank":
        # Raw extracted bank/GL are used when available; cleaned matching records are fallback.
        bank = result.get("bank_data") if isinstance(result,dict) else None
        gl = result.get("gl_data") if isinstance(result,dict) else None
        frames=source_frames or []
        if bank is None and len(frames)>0: bank=frames[0]
        if gl is None and len(frames)>1: gl=frames[1]
        if bank is not None:
            for amount_col in [c for c in ["Amount","Withdrawal","Withdrawals","Deposit","Deposits"] if c in bank.columns]:
                signals += _records(bank,module_name,"Bank Statement",amount_col)
        if gl is not None:
            for amount_col in [c for c in ["Amount","Debit","Debits","Credit","Credits"] if c in gl.columns]:
                signals += _records(gl,module_name,"General Ledger",amount_col)
    else:
        frames=source_frames or []
        for i,df in enumerate(frames[:2]):
            for amount_col in [c for c in ["Canonical Amount","Amount","Debit","Credit"] if c in df.columns]:
                signals += _records(df,module_name,"Statement" if i==0 else "Company Ledger",amount_col,"Source ID")
    return signals[:100]
