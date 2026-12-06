"""Regression tests for all three business-friendly Excel report builders."""
from io import BytesIO
from openpyxl import load_workbook
from pdf_extractor import extract_bank_pdf
from excel_extractor import extract_gl_excel
from data_validator import validate_bank, validate_gl
from data_cleaner import clean_bank, clean_gl
from matching_engine import reconcile
from report_generator import build_report


def run():
    bank, bank_meta = extract_bank_pdf("sample_data/sample_bank_statement.pdf")
    gl, gl_meta = extract_gl_excel("sample_data/sample_company_general_ledger.xlsx")
    issues = validate_bank(bank, bank_meta) + validate_gl(gl)
    result = reconcile(clean_bank(bank), clean_gl(gl))
    report = build_report(result, issues, bank_meta, gl_meta, bank_raw=bank, gl_raw=gl)
    wb = load_workbook(BytesIO(report), data_only=True)
    for sheet in ("Bank Statement Data", "General Ledger Data"):
        ws = wb[sheet]
        headers = [c.value for c in ws[1]]
        assert headers[-2:] == ["Reconciliation Status", "FIN-AI Comments"]
        assert ws.max_row == 91
        assert len(ws.conditional_formatting) > 0
    assert "Requires Your Review" in wb.sheetnames
    assert "Bank Not in General Ledger" in wb.sheetnames
    assert "Ledger Not in Bank Statement" in wb.sheetnames
    assert wb["Summary"].cell(2, 1).value == "Report Generated At"
    print("PASS: Bank report source comments, statuses, conditional formatting and business-friendly worksheets.")


if __name__ == "__main__":
    run()
