"""Extract bank transactions from text-readable PDF statements.

Supports table-based extraction and a text-line fallback for statements whose
PDF tables are not detected reliably by pdfplumber.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pdfplumber


ALIASES = {
    "date": "date",
    "description": "description",
    "narration": "description",
    "particulars": "description",
    "withdrawal (inr)": "withdrawal",
    "withdrawal": "withdrawal",
    "debit": "withdrawal",
    "deposit (inr)": "deposit",
    "deposit": "deposit",
    "credit": "deposit",
    "balance (inr)": "balance",
    "balance": "balance",
}

# Amounts may be printed in Indian grouping (2,51,250.00). Some PDFs insert
# stray spaces inside a number when extracting positioned text ("2 ,51,250.00"
# or "1 7,150.67"), so internal spaces are accepted and removed later.
_MONEY_TOKEN = r"(?:\d[\d, ]*\.\d{2}|[-—–])"
_TRANSACTION_LINE = re.compile(
    rf"^\s*(\d{{1,2}}[-/](?:\d{{1,2}}|[A-Za-z]{{3,}})[-/]\d{{2,4}})"
    rf"\s+(.+?)\s+({_MONEY_TOKEN})\s+({_MONEY_TOKEN})\s+({_MONEY_TOKEN})\s*$",
    re.IGNORECASE,
)
_OPENING_BALANCE = re.compile(
    r"Opening\s+balance\s*:\s*(?:(?:Rs\.?|INR|₹)\s*)?([\d, ]+\.\d{2})",
    re.IGNORECASE,
)


def _amount(value: Any) -> float:
    """Convert a statement amount to float; blank/dash means zero."""
    if value is None:
        return 0.0
    cleaned = str(value).strip()
    if cleaned in ("", "-", "—", "–"):
        return 0.0
    cleaned = re.sub(r"\s+", "", cleaned)
    cleaned = cleaned.replace(",", "").replace("₹", "")
    cleaned = re.sub(r"^(?:Rs\.?|INR)", "", cleaned, flags=re.IGNORECASE)
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    return float(cleaned)


def _parse_date(value: Any) -> pd.Timestamp:
    return pd.to_datetime(str(value).strip(), dayfirst=True, errors="raise")


def _normalise_row(date_value: Any, description: Any, withdrawal: Any,
                   deposit: Any, balance: Any, page_no: int) -> Dict[str, Any]:
    return {
        "Date": _parse_date(date_value),
        "Description": str(description).strip(),
        "Withdrawal": _amount(withdrawal),
        "Deposit": _amount(deposit),
        "Balance": _amount(balance),
        "Source Page": page_no,
    }


def _row_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
    return (
        row["Date"], row["Description"], row["Withdrawal"],
        row["Deposit"], row["Balance"], row["Source Page"],
    )


def _extract_table_rows(page: Any, page_no: int) -> List[Dict[str, Any]]:
    """Extract rows where pdfplumber can identify a five-column table."""
    extracted: List[Dict[str, Any]] = []
    for table in page.extract_tables() or []:
        if not table:
            continue
        header = [str(cell or "").strip().lower() for cell in table[0]]
        mapped = [ALIASES.get(name) for name in header]
        required = ("date", "description", "withdrawal", "deposit", "balance")
        if not all(column in mapped for column in required):
            continue
        indexes = {column: mapped.index(column) for column in required}

        for raw_row in table[1:]:
            if not raw_row or len(raw_row) <= max(indexes.values()):
                continue
            date_value = raw_row[indexes["date"]]
            description = raw_row[indexes["description"]]
            if not date_value or not description:
                continue
            try:
                extracted.append(_normalise_row(
                    date_value,
                    description,
                    raw_row[indexes["withdrawal"]],
                    raw_row[indexes["deposit"]],
                    raw_row[indexes["balance"]],
                    page_no,
                ))
            except (TypeError, ValueError):
                # The text-line parser below gets another chance to read it.
                continue
    return extracted


def _extract_text_rows(text: str, page_no: int) -> List[Dict[str, Any]]:
    """Parse transaction lines ending in withdrawal, deposit and balance."""
    extracted: List[Dict[str, Any]] = []
    for line in text.splitlines():
        match = _TRANSACTION_LINE.match(line)
        if not match:
            continue
        date_value, description, withdrawal, deposit, balance = match.groups()
        try:
            extracted.append(_normalise_row(
                date_value, description, withdrawal, deposit, balance, page_no
            ))
        except (TypeError, ValueError):
            continue
    return extracted


def extract_bank_pdf(file_or_path: Any):
    """Return (transactions_dataframe, extraction_metadata).

    The DataFrame columns are Date, Description, Withdrawal, Deposit, Balance
    and Source Page. Opening and closing balances are returned in metadata.
    """
    rows: List[Dict[str, Any]] = []
    seen = set()
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None
    page_count = 0
    text_characters = 0

    with pdfplumber.open(file_or_path) as pdf:
        page_count = len(pdf.pages)
        for page_no, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            text_characters += len(text)

            if opening_balance is None:
                opening_match = _OPENING_BALANCE.search(text)
                if opening_match:
                    try:
                        opening_balance = _amount(opening_match.group(1))
                    except ValueError:
                        pass

            # Use both approaches. Table extraction is useful for conventional
            # PDFs; line parsing fills gaps when table detection is incomplete.
            page_rows = _extract_table_rows(page, page_no)
            page_rows.extend(_extract_text_rows(text, page_no))

            for row in page_rows:
                key = _row_key(row)
                if key not in seen:
                    rows.append(row)
                    seen.add(key)

    if text_characters < 30:
        raise ValueError(
            "This PDF appears to be scanned or contains no readable text. "
            "OCR is not included in V1. Please upload a text-readable PDF."
        )

    if not rows:
        raise ValueError(
            "No transaction rows could be extracted. The PDF may use an "
            "unsupported layout or may require OCR. V1 supports text-readable "
            "statements with Date, Description, Withdrawal, Deposit and Balance."
        )

    dataframe = pd.DataFrame(rows, columns=[
        "Date", "Description", "Withdrawal", "Deposit", "Balance", "Source Page"
    ])
    dataframe["Date"] = pd.to_datetime(dataframe["Date"], errors="raise")

    # If the statement does not print its opening balance, infer it from the
    # first transaction's closing balance and movement.
    if opening_balance is None:
        first = dataframe.iloc[0]
        opening_balance = float(
            first["Balance"] - first["Deposit"] + first["Withdrawal"]
        )

    closing_balance = float(dataframe.iloc[-1]["Balance"])

    metadata = {
        "pages": page_count,
        "transactions_extracted": len(dataframe),
        "opening_balance": opening_balance,
        "closing_balance": closing_balance,
    }
    return dataframe, metadata
