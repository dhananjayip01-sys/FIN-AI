"""Smoke tests for the 125-row demonstration datasets and generated working papers."""
from pathlib import Path
from io import BytesIO
import pandas as pd
from openpyxl import load_workbook
from reconciliation_common import load_table, normalise_entries, validate_entries
from vendor_matcher import reconcile_vendor
from customer_matcher import reconcile_customer
from allocation_engine import propose_reference_allocations
from ap_ar_report import build_ap_ar_report

DATA = Path(__file__).resolve().parent / "sample_data"


def _check_module(module, statement_file, ledger_file, engine, sign, ledger_label):
    statement, _ = load_table(DATA / statement_file)
    ledger, _ = load_table(DATA / ledger_file)
    assert len(statement) == len(ledger) == 125
    name_col = "Counterparty"
    assert statement[name_col].nunique() == 1
    assert ledger[name_col].nunique() == 1
    assert statement[name_col].iloc[0] == ledger[name_col].iloc[0]

    result = engine(statement, ledger, sign, sign)
    assert len(result["matched"]) == 96
    assert len(result["review"]) == 1
    assert len(result["statement_only"]) == 29
    assert len(result["ledger_only"]) == 29

    left_label = f"{module} Statement"
    issues = validate_entries(normalise_entries(statement, module, left_label, sign), left_label)
    issues += validate_entries(normalise_entries(ledger, module, ledger_label, sign), ledger_label)
    allocations = propose_reference_allocations(
        pd.concat([result["statement"], result["ledger"]], ignore_index=True), module
    )
    assert not allocations.empty

    report = build_ap_ar_report(
        result, module, issues, suggestions=allocations,
        statement_raw=statement, ledger_raw=ledger
    )
    wb = load_workbook(BytesIO(report), data_only=True)
    statement_ws = wb[f"{module} Statement Data"]
    ledger_ws = wb[ledger_label]
    for ws in (statement_ws, ledger_ws):
        headers = [c.value for c in ws[1]]
        assert headers[-2:] == ["Reconciliation Status", "FIN-AI Comments"]
        assert ws.max_row == 126
        assert len(ws.conditional_formatting) > 0
    assert "Allocation Details" in wb.sheetnames
    assert "Requires Your Review" in wb.sheetnames
    assert ("Vendor Not in Company AP" if module == "Vendor" else "Customer Not in Company AR") in wb.sheetnames


def run():
    _check_module(
        "Vendor", "sample_vendor_statement.xlsx", "sample_company_ap_ledger.xlsx",
        reconcile_vendor, "credit_minus_debit", "Company AP Ledger"
    )
    _check_module(
        "Customer", "sample_customer_statement.xlsx", "sample_company_ar_ledger.xlsx",
        reconcile_customer, "credit_minus_debit", "Company AR Ledger"
    )
    print("PASS: 125-row Vendor/Customer samples, constant counterparties, reconciliation exceptions, allocation suggestions and formatted reports.")


if __name__ == "__main__":
    run()
