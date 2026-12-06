"""Create a professionally formatted, user-friendly reconciliation workbook."""
from io import BytesIO
from datetime import datetime
from collections import defaultdict
import pandas as pd
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter
from exception_handler import prepare_exceptions

FONT_NAME = "Poppins"
FONT_SIZE = 9
NAVY = "17365D"
BLUE = "D9EAF7"
GREEN = "E2F0D9"
YELLOW = "FFF2CC"
RED = "F4CCCC"
GREY = "E7E6E6"


def _issue_comments(issues, source):
    result = defaultdict(list)
    for issue in issues:
        if str(issue.get("Source", "")).lower() != source.lower():
            continue
        row = issue.get("Row")
        if row == "Statement":
            continue
        try:
            result[int(row)].append((str(issue.get("Severity", "Warning")), str(issue.get("Comment") or issue.get("Issue", ""))))
        except (TypeError, ValueError):
            continue
    return result


def _source_sheet(raw_df, source, result, issues):
    """Preserve source fields and append a structured status plus explanation."""
    df = raw_df.copy().reset_index(drop=True)
    validation = _issue_comments(issues, source)
    matched_rows, review_rows, unmatched_rows = {}, set(), set()

    if source == "bank":
        for item in result.get("matched", []):
            matched_rows[int(item.get("Bank Transaction", 0))] = (
                "Matched — " + ("Direct Match" if item.get("Matching Stage") == "Stage 1" else "Description-Assisted Match")
            )
        for item in result.get("manual_review", []):
            if item.get("Bank Transaction") is not None:
                review_rows.add(int(item["Bank Transaction"]))
        unmatched_rows = {int(i) + 1 for i in result.get("bank_only", pd.DataFrame()).index}
        review_reason = {int(x.get("Bank Transaction")): x.get("Reason", "Possible match requires confirmation.")
                         for x in result.get("manual_review", []) if x.get("Bank Transaction") is not None}
    else:
        for item in result.get("matched", []):
            matched_rows[int(item.get("GL Transaction", 0))] = (
                "Matched — " + ("Direct Match" if item.get("Matching Stage") == "Stage 1" else "Description-Assisted Match")
            )
        for item in result.get("manual_review", []):
            review_rows.update(int(i) + 1 for i in item.get("Candidate GL Rows", []))
        unmatched_rows = {int(i) + 1 for i in result.get("gl_only", pd.DataFrame()).index}
        review_reason = {}
        for item in result.get("manual_review", []):
            for i in item.get("Candidate GL Rows", []):
                review_reason[int(i) + 1] = item.get("Reason", "Possible match requires confirmation.")

    statuses, comments = [], []
    for row_no in range(1, len(df) + 1):
        validation_row = row_no
        if source == "gl" and "Source Row" in df.columns:
            try:
                validation_row = int(df.iloc[row_no - 1]["Source Row"])
            except (TypeError, ValueError):
                validation_row = row_no
        validation_items = validation.get(validation_row, [])
        errors = [x for x in validation_items if x[0].lower() == "error"]
        if errors:
            status = "Data Issue"
        elif row_no in review_rows or validation_items:
            status = "Requires Your Review"
        elif row_no in matched_rows:
            status = "Matched"
        else:
            status = "Not Matched"

        if row_no in matched_rows:
            explanation = matched_rows[row_no]
        elif row_no in review_reason:
            explanation = str(review_reason[row_no])
        elif row_no in unmatched_rows:
            explanation = ("No corresponding transaction was identified in the company General Ledger."
                           if source == "bank" else
                           "No corresponding transaction was identified in the Bank Statement.")
        elif status == "Data Issue":
            explanation = "Source data requires correction before reliable reconciliation."
        else:
            explanation = "No confirmed corresponding transaction was identified."

        issue_text = [message for _, message in validation_items]
        statuses.append(status)
        comments.append(" | ".join(dict.fromkeys([explanation] + issue_text)))

    df["Reconciliation Status"] = statuses
    df["FIN-AI Comments"] = comments
    return df


def _friendly_matched(df):
    if df.empty:
        return df
    out = df.copy()
    if "Matching Stage" in out.columns:
        out["Matching Method"] = out["Matching Stage"].map({
            "Stage 1": "Direct Match", "Stage 2": "Description-Assisted Match"
        }).fillna(out["Matching Stage"])
        out = out.drop(columns=["Matching Stage"])
    if "Match Basis" in out.columns:
        out["Match Basis"] = out["Match Basis"].map({
            "Stage 1": "Direct Match", "Stage 2": "Description-Assisted Match"
        }).fillna(out["Match Basis"])
    return out


def _format_workbook(writer):
    wb = writer.book
    thin_grey = Side(style="thin", color="D9E1F2")
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = False
        ws.freeze_panes = "A2" if ws.title != "Summary" else "A2"
        if ws.max_row >= 1 and ws.max_column >= 1:
            ws.auto_filter.ref = ws.dimensions if ws.title != "Summary" else None
        for row in ws.iter_rows():
            for cell in row:
                cell.font = Font(name=FONT_NAME, size=FONT_SIZE, color="222222")
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                cell.border = Border(bottom=thin_grey)
        for cell in ws[1]:
            cell.fill = PatternFill("solid", fgColor=NAVY)
            cell.font = Font(name=FONT_NAME, size=FONT_SIZE, bold=True, color="FFFFFF")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 30
        for col_idx in range(1, ws.max_column + 1):
            letter = get_column_letter(col_idx)
            values = [str(ws.cell(r, col_idx).value or "") for r in range(1, min(ws.max_row, 250) + 1)]
            width = min(max(max((len(v) for v in values), default=10) + 2, 12), 48)
            header = str(ws.cell(1, col_idx).value or "").lower()
            if any(word in header for word in ("description", "particulars", "comment", "reason", "action")):
                width = max(width, 34)
            ws.column_dimensions[letter].width = width
        # Use date and INR formats consistently without changing underlying values.
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                header = str(ws.cell(1, cell.column).value or "").lower()
                if "date" in header and cell.value is not None:
                    cell.number_format = "dd-mmm-yyyy"
                if any(term in header for term in ("amount", "withdrawal", "deposit", "balance", "debit", "credit")):
                    if isinstance(cell.value, (int, float)):
                        cell.number_format = '₹#,##0.00;[Red](₹#,##0.00);-'
        # Source sheets: colour the structured status column and adjacent comments.
        headers = {str(c.value): c.column for c in ws[1]}
        if "Reconciliation Status" in headers:
            status_col = get_column_letter(headers["Reconciliation Status"])
            comment_col = get_column_letter(headers["FIN-AI Comments"])
            for col in (status_col, comment_col):
                rng = f"{col}2:{col}{max(ws.max_row, 2)}"
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Matched"'], fill=PatternFill("solid", fgColor=GREEN)))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Requires Your Review"'], fill=PatternFill("solid", fgColor=YELLOW)))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Not Matched"'], fill=PatternFill("solid", fgColor=RED)))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{status_col}2="Data Issue"'], fill=PatternFill("solid", fgColor="FCE4D6")))
    # Summary gets a more legible two-column report layout.
    if "Summary" in wb.sheetnames:
        ws = wb["Summary"]
        ws.column_dimensions["A"].width = 42
        ws.column_dimensions["B"].width = 30
        for r in range(2, ws.max_row + 1):
            ws.cell(r, 1).font = Font(name=FONT_NAME, size=FONT_SIZE, bold=True, color=NAVY)
            if r % 2 == 0:
                for c in range(1, 3):
                    ws.cell(r, c).fill = PatternFill("solid", fgColor="F3F6FA")


def build_report(result, validation_issues, bank_meta, gl_meta, bank_raw=None, gl_raw=None):
    bank_only, gl_only, review = prepare_exceptions(result)
    matched = _friendly_matched(pd.DataFrame(result["matched"]))
    if matched.empty:
        matched = pd.DataFrame(columns=["Match ID", "Bank Ref.", "GL Ref.", "Date", "Signed Amount", "Matching Method", "Comments"])
    issues = pd.DataFrame(validation_issues)
    if issues.empty:
        issues = pd.DataFrame(columns=["Source", "Row", "Severity", "Issue", "Comment"])
    if review.empty:
        review = pd.DataFrame(columns=["Bank Ref.", "Bank Transaction", "Candidate GL Refs",
                                       "Best Description Similarity (%)",
                                       "Difference Between Top Two Candidates", "Reason", "Suggested Action"])
    if bank_only.empty:
        bank_only = pd.DataFrame(columns=list(result.get("bank_only", pd.DataFrame()).columns) + ["Comments"])
    if gl_only.empty:
        gl_only = pd.DataFrame(columns=list(result.get("gl_only", pd.DataFrame()).columns) + ["Comments"])
    cfg = result.get("config", {})
    stage1_count = sum(1 for x in result.get("matched", []) if x.get("Matching Stage") == "Stage 1")
    stage2_count = sum(1 for x in result.get("matched", []) if x.get("Matching Stage") == "Stage 2")
    summary = pd.DataFrame([
        ["Report Generated At", datetime.now().astimezone().strftime("%d-%b-%Y %H:%M:%S %Z")],
        ["Bank transactions extracted", bank_meta.get("transactions_extracted", 0)],
        ["General Ledger transactions extracted", gl_meta.get("transactions_extracted", 0)],
        ["Direct matches", stage1_count],
        ["Description-assisted matches", stage2_count],
        ["Total matched transactions", len(result.get("matched", []))],
        ["Transactions Requiring Your Review", len(review)],
        ["Bank Transactions Not in General Ledger", len(bank_only)],
        ["General Ledger Transactions Not in Bank Statement", len(gl_only)],
        ["Validation observations", len(issues)],
        ["Allowed Amount Difference", f"₹{cfg.get('amount_tolerance', 1.00):.2f}"],
        ["Allowed Date Difference", f"±{cfg.get('date_tolerance_days', 2)} calendar days"],
        ["Minimum Required Similarity", f"{cfg.get('fuzzy_threshold', 85)}%"],
        ["Difference Between the Two Best Candidates (minimum)", f"{cfg.get('score_margin', 5)} points"],
    ], columns=["Reconciliation Summary", "Result"])

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary.to_excel(writer, index=False, sheet_name="Summary")
        if bank_raw is not None:
            _source_sheet(bank_raw, "bank", result, validation_issues).to_excel(writer, index=False, sheet_name="Bank Statement Data")
        if gl_raw is not None:
            _source_sheet(gl_raw, "gl", result, validation_issues).to_excel(writer, index=False, sheet_name="General Ledger Data")
        matched.to_excel(writer, index=False, sheet_name="Matched Transactions")
        review.rename(columns={"Best Similarity (%)": "Description Similarity (%)", "Score Margin": "Difference Between the Two Best Candidates", "Candidate GL Refs": "Possible Matching General Ledger Transactions", "Reason": "Review Reason", "Suggested Action": "Recommended Action"}).to_excel(writer, index=False, sheet_name="Requires Your Review")
        bank_only.to_excel(writer, index=False, sheet_name="Bank Not in General Ledger")
        gl_only.to_excel(writer, index=False, sheet_name="Ledger Not in Bank Statement")
        issues.to_excel(writer, index=False, sheet_name="Validation Comments")
        _format_workbook(writer)
    output.seek(0)
    return output.getvalue()
