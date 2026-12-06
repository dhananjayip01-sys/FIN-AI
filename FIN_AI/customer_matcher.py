"""Customer statement vs AR ledger document matching."""
from vendor_matcher import _match
from reconciliation_common import normalise_entries

def reconcile_customer(statement, ar, statement_sign='debit_minus_credit', ledger_sign='debit_minus_credit', amount_tolerance=0.01):
    s=normalise_entries(statement,'Customer','Customer Statement',statement_sign)
    a=normalise_entries(ar,'Customer','Company AR Ledger',ledger_sign)
    return _match(s,a,amount_tolerance)
