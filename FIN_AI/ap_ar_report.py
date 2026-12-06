"""Business-friendly Excel working papers for Vendor and Customer reconciliation."""
from io import BytesIO
from datetime import datetime
import pandas as pd
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter

FONT_NAME = "Poppins"
NAVY = "17365D"
GREEN = "E2F0D9"
YELLOW = "FFF2CC"
RED = "F4CCCC"
ORANGE = "FCE4D6"
PALE_BLUE = "F3F6FA"

INTERNAL_COLUMNS = {
    "Counterparty Key", "Document Key", "Document Type Key", "Canonical Amount",
    "Source ID", "Module", "Source Side", "Source File", "Source Row"
}



def _amount_text(value):
    try:
        return f"₹{float(value):,.2f}"
    except (TypeError, ValueError):
        return str(value)


def _unmatched_reason(row, opposite, side):
    """Explain the strongest identifiable document-level difference without guessing."""
    doc_key = str(row.get("Document Key", "") or "")
    cp_key = str(row.get("Counterparty Key", "") or "")
    if not doc_key:
        return "Document reference is missing; no corresponding document could be confirmed."
    same_doc = opposite[opposite["Document Key"].astype(str).eq(doc_key)]
    if same_doc.empty:
        return ("No corresponding company-ledger document was identified."
                if side == "statement" else
                "No corresponding statement document was identified.")
    same_party = same_doc[same_doc["Counterparty Key"].astype(str).eq(cp_key)]
    if same_party.empty:
        return "Counterparty Difference — the document reference exists, but the counterparty name differs."
    candidate = same_party.iloc[0]
    own_currency, other_currency = str(row.get("Currency", "")), str(candidate.get("Currency", ""))
    own_type, other_type = str(row.get("Document Type", "")), str(candidate.get("Document Type", ""))
    own_amount, other_amount = float(row.get("Canonical Amount", 0)), float(candidate.get("Canonical Amount", 0))
    if own_currency != other_currency:
        return f"Currency Difference — this record is {own_currency}; the corresponding company record is {other_currency}."
    if own_type.strip().upper() != other_type.strip().upper():
        return f"Document Type Difference — this record is {own_type}; the corresponding company record is {other_type}."
    difference = abs(abs(own_amount) - abs(other_amount))
    if difference > 0.01:
        if side == "statement":
            return f"Amount Difference — statement amount {_amount_text(own_amount)}; company ledger amount {_amount_text(other_amount)}; difference {_amount_text(difference)}."
        return f"Amount Difference — company ledger amount {_amount_text(own_amount)}; statement amount {_amount_text(other_amount)}; difference {_amount_text(difference)}."
    own_date, other_date = row.get("Document Date"), candidate.get("Document Date")
    if pd.notna(own_date) and pd.notna(other_date):
        days = abs((pd.Timestamp(own_date) - pd.Timestamp(other_date)).days)
        if days:
            return f"Date Difference — the document dates differ by {days} calendar day(s)."
    return "A corresponding document reference exists, but it could not be uniquely matched. Review the source records."

def _status_comment(source_df, result, issues, side, source_label):
    """Create row-aligned business status/comments using original source row numbers."""
    df = source_df.copy().reset_index(drop=True)
    if "Source Row" not in df.columns:
        df["Source Row"] = range(2, len(df) + 2)
    if "Source ID" not in df.columns:
        # Reuse the engine's source IDs so review candidates map to the right source rows.
        normalized = result.get(side, pd.DataFrame())
        id_by_row = {}
        if not normalized.empty and {"Source Row", "Source ID"}.issubset(normalized.columns):
            id_by_row = dict(zip(normalized["Source Row"].astype(int), normalized["Source ID"].astype(str)))
        df["Source ID"] = [id_by_row.get(int(r), "") for r in df["Source Row"]]

    matched, review, unmatched = {}, {}, set()
    own_normalized = result.get(side, pd.DataFrame())
    opposite_normalized = result.get("ledger" if side == "statement" else "statement", pd.DataFrame())
    if side == "statement":
        for _, m in result.get("matched", pd.DataFrame()).iterrows():
            message = "Matched — Direct Match (Document Reference)"
            if pd.notna(m.get("Statement Source Row")) and pd.notna(m.get("Ledger Source Row")):
                left_date = own_normalized.loc[own_normalized["Source Row"].eq(int(m["Statement Source Row"])), "Document Date"]
                right_date = opposite_normalized.loc[opposite_normalized["Source Row"].eq(int(m["Ledger Source Row"])), "Document Date"]
                if not left_date.empty and not right_date.empty and pd.notna(left_date.iloc[0]) and pd.notna(right_date.iloc[0]):
                    days = abs((left_date.iloc[0] - right_date.iloc[0]).days)
                    if days:
                        message += f"; date difference {days} calendar day(s)"
            matched[int(m["Statement Source Row"])] = message
        for _, r in result.get("review", pd.DataFrame()).iterrows():
            review[str(r.get("Statement ID", ""))] = str(r.get("Reason", "Possible match requires confirmation."))
        unmatched = set(result.get("statement_only", pd.DataFrame()).get("Source Row", pd.Series(dtype=int)).dropna().astype(int))
    else:
        for _, m in result.get("matched", pd.DataFrame()).iterrows():
            message = "Matched — Direct Match (Document Reference)"
            if pd.notna(m.get("Statement Source Row")) and pd.notna(m.get("Ledger Source Row")):
                left_date = opposite_normalized.loc[opposite_normalized["Source Row"].eq(int(m["Statement Source Row"])), "Document Date"]
                right_date = own_normalized.loc[own_normalized["Source Row"].eq(int(m["Ledger Source Row"])), "Document Date"]
                if not left_date.empty and not right_date.empty and pd.notna(left_date.iloc[0]) and pd.notna(right_date.iloc[0]):
                    days = abs((left_date.iloc[0] - right_date.iloc[0]).days)
                    if days:
                        message += f"; date difference {days} calendar day(s)"
            matched[int(m["Ledger Source Row"])] = message
        for _, r in result.get("review", pd.DataFrame()).iterrows():
            for candidate in str(r.get("Candidate Ledger IDs", "")).split(","):
                candidate = candidate.strip()
                if candidate:
                    review[candidate] = str(r.get("Reason", "Possible match requires confirmation."))
        unmatched = set(result.get("ledger_only", pd.DataFrame()).get("Source Row", pd.Series(dtype=int)).dropna().astype(int))

    issue_map = {}
    for issue in issues or []:
        if str(issue.get("Source", "")).strip().lower() != source_label.lower():
            continue
        try:
            issue_map.setdefault(int(issue.get("Row")), []).append(issue)
        except (TypeError, ValueError):
            continue

    statuses, comments = [], []
    for _, row in df.iterrows():
        source_row = int(row["Source Row"])
        source_id = str(row.get("Source ID", ""))
        row_issues = issue_map.get(source_row, [])
        error_issues = [x for x in row_issues if str(x.get("Severity", "")).lower() == "error"]
        warning_issues = [x for x in row_issues if str(x.get("Severity", "")).lower() != "error"]
        if error_issues:
            status = "Data Issue"
            explanations = [str(x.get("Comment") or x.get("Issue") or "Data validation issue.") for x in error_issues]
        elif warning_issues:
            status = "Requires Your Review"
            explanations = [str(x.get("Comment") or x.get("Issue") or "Please verify the source data.") for x in warning_issues]
        elif source_row in matched:
            status = "Matched"
            explanations = [matched[source_row]]
        elif source_id in review:
            status = "Requires Your Review"
            explanations = [review[source_id]]
        elif source_row in unmatched:
            status = "Not Matched"
            own_row = own_normalized.loc[own_normalized["Source Row"].eq(source_row)] if not own_normalized.empty else pd.DataFrame()
            if not own_row.empty and not opposite_normalized.empty:
                explanations = [_unmatched_reason(own_row.iloc[0], opposite_normalized, side)]
            else:
                explanations = ["No corresponding company-ledger transaction was identified." if side == "statement" else "No corresponding statement transaction was identified."]
        else:
            status = "Not Matched"
            explanations = ["No confirmed corresponding transaction was identified."]
        statuses.append(status)
        comments.append(" | ".join(dict.fromkeys(explanations)))

    df["Reconciliation Status"] = statuses
    df["FIN-AI Comments"] = comments
    return df.drop(columns=[c for c in INTERNAL_COLUMNS if c in df.columns], errors="ignore")


def _friendly_columns(df):
    out = df.copy()
    renames = {
        "Match Basis": "Matching Method",
        "Candidate Ledger IDs": "Possible Matching Company Transactions",
        "Statement ID": "Statement Record ID",
        "Ledger ID": "Company Ledger Record ID",
        "Reason": "Review Reason",
        "Suggested Action": "Recommended Action",
    }
    return out.rename(columns={k: v for k, v in renames.items() if k in out.columns})


def _format_workbook(writer):
    thin = Side(style="thin", color="D9E1F2")
    for ws in writer.book.worksheets:
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = "A2"
        if ws.title != "Summary" and ws.max_row >= 1:
            ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows():
            for cell in row:
                cell.font = Font(name=FONT_NAME, size=9, color="222222")
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                cell.border = Border(bottom=thin)
        for cell in ws[1]:
            cell.fill = PatternFill("solid", fgColor=NAVY)
            cell.font = Font(name=FONT_NAME, size=9, bold=True, color="FFFFFF")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 32
        for col_idx in range(1, ws.max_column + 1):
            letter = get_column_letter(col_idx)
            header = str(ws.cell(1, col_idx).value or "").lower()
            vals = [str(ws.cell(r, col_idx).value or "") for r in range(1, min(ws.max_row, 250) + 1)]
            width = min(max(max((len(v) for v in vals), default=10) + 2, 12), 48)
            if any(k in header for k in ("comment", "reason", "action", "description")):
                width = 42
            ws.column_dimensions[letter].width = width
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                header = str(ws.cell(1, cell.column).value or "").lower()
                if "date" in header and cell.value is not None:
                    cell.number_format = "dd-mmm-yyyy"
                if any(k in header for k in ("amount", "debit", "credit", "value", "difference")) and isinstance(cell.value, (int, float)):
                    cell.number_format = '₹#,##0.00;[Red](₹#,##0.00);-'
        headers = {str(c.value): c.column for c in ws[1]}
        if "Reconciliation Status" in headers:
            status_col = get_column_letter(headers["Reconciliation Status"])
            target_cols = [status_col]
            if "FIN-AI Comments" in headers:
                target_cols.append(get_column_letter(headers["FIN-AI Comments"]))
            for col in target_cols:
                rng = f"{col}2:{col}{max(ws.max_row, 2)}"
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Matched"'], fill=PatternFill("solid", fgColor=GREEN)))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Requires Your Review"'], fill=PatternFill("solid", fgColor=YELLOW)))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Not Matched"'], fill=PatternFill("solid", fgColor=RED)))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Data Issue"'], fill=PatternFill("solid", fgColor=ORANGE)))
        if ws.title == "Summary":
            ws.column_dimensions["A"].width = 48
            ws.column_dimensions["B"].width = 32
            for r in range(2, ws.max_row + 1):
                ws.cell(r, 1).font = Font(name=FONT_NAME, size=9, bold=True, color=NAVY)
                if r % 2 == 0:
                    for c in range(1, 3):
                        ws.cell(r, c).fill = PatternFill("solid", fgColor=PALE_BLUE)


def build_ap_ar_report(result, module, issues, allocations=None, suggestions=None,
                       statement_raw=None, ledger_raw=None):
    """Build a business-friendly AP/AR workbook with source-level status and comments."""
    is_vendor = module == "Vendor"
    label = "Vendor" if is_vendor else "Customer"
    statement_name = f"{label} Statement Data"
    ledger_name = "Company AP Ledger" if is_vendor else "Company AR Ledger"
    statement_only_name = f"{label} Transactions Not in Company Ledger"
    ledger_only_name = "Company Ledger Transactions Not in Statement"
    statement_only_sheet = "Vendor Not in Company AP" if is_vendor else "Customer Not in Company AR"
    ledger_only_sheet = "Company AP Not in Vendor" if is_vendor else "Company AR Not in Customer"

    statement_source = statement_raw if statement_raw is not None else result["statement"]
    ledger_source = ledger_raw if ledger_raw is not None else result["ledger"]
    statement_sheet = _status_comment(statement_source, result, issues, "statement", statement_name.replace(" Data", ""))
    ledger_sheet = _status_comment(ledger_source, result, issues, "ledger", ledger_name)

    matched = _friendly_columns(result.get("matched", pd.DataFrame()))
    if not matched.empty:
        if {"Statement Amount", "Ledger Amount"}.issubset(matched.columns):
            matched["Amount Difference"] = (matched["Statement Amount"] - matched["Ledger Amount"]).abs().round(2)
        statement_dates = result["statement"].set_index("Source Row")["Document Date"]
        ledger_dates = result["ledger"].set_index("Source Row")["Document Date"]
        matched["Statement Date"] = matched["Statement Source Row"].map(statement_dates)
        matched["Company Ledger Date"] = matched["Ledger Source Row"].map(ledger_dates)
        matched["Date Difference (Days)"] = [
            abs((a - b).days) if pd.notna(a) and pd.notna(b) else None
            for a, b in zip(matched["Statement Date"], matched["Company Ledger Date"])
        ]
    review = _friendly_columns(result.get("review", pd.DataFrame()))
    statement_only = result.get("statement_only", pd.DataFrame()).copy()
    ledger_only = result.get("ledger_only", pd.DataFrame()).copy()
    for frame in (statement_only, ledger_only):
        for col in INTERNAL_COLUMNS:
            if col in frame.columns:
                frame.drop(columns=col, inplace=True)

    confirmed = allocations.copy() if allocations is not None else pd.DataFrame()
    proposed = suggestions.copy() if suggestions is not None else pd.DataFrame()
    if not confirmed.empty:
        confirmed = confirmed.copy()
        confirmed["Allocation Status"] = "Confirmed for this session"
        if "Allocated Amount" in confirmed and "Suggested Amount" not in confirmed:
            confirmed = confirmed.rename(columns={"Allocated Amount": "Suggested Amount"})
    if not proposed.empty:
        proposed = proposed.copy()
        proposed["Allocation Status"] = "Suggested — awaiting confirmation"
    allocation_detail = pd.concat([proposed, confirmed], ignore_index=True, sort=False)

    summary = pd.DataFrame([
        ["Reconciliation Module", f"{label} Reconciliation ({'AP' if is_vendor else 'AR'})"],
        ["Report Generated At", datetime.now().astimezone().strftime("%d-%b-%Y %H:%M:%S %Z")],
        ["Statement Transactions", len(result["statement"])],
        ["Company Ledger Transactions", len(result["ledger"])],
        ["Direct Matches", len(matched)],
        ["Transactions Requiring Your Review", len(result["review"])],
        [statement_only_name, len(result["statement_only"])],
        [ledger_only_name, len(result["ledger_only"])],
        ["Validation Observations", len(issues or [])],
        ["Allocation Suggestions", len(proposed)],
        ["Allocations Confirmed in This Session", len(confirmed)],
        ["Matching Policy", "Counterparty, document type, document number, currency and amount must agree."],
        ["Review Policy", "Similarity-based candidates are suggestions only and require human confirmation."],
        ["Posting Control", "No accounting or ERP entries are posted by FIN-AI."],
    ], columns=["Reconciliation Summary", "Result"])

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary.to_excel(writer, index=False, sheet_name="Summary")
        statement_sheet.to_excel(writer, index=False, sheet_name=statement_name[:31])
        ledger_sheet.to_excel(writer, index=False, sheet_name=ledger_name[:31])
        matched.to_excel(writer, index=False, sheet_name="Matched Transactions")
        review.to_excel(writer, index=False, sheet_name="Requires Your Review")
        statement_only.to_excel(writer, index=False, sheet_name=statement_only_sheet)
        ledger_only.to_excel(writer, index=False, sheet_name=ledger_only_sheet)
        allocation_detail.to_excel(writer, index=False, sheet_name="Allocation Details")
        pd.DataFrame(issues or [], columns=["Source", "Row", "Severity", "Issue", "Comment"]).to_excel(writer, index=False, sheet_name="Validation Comments")
        _format_workbook(writer)
    output.seek(0)
    return output.getvalue()
