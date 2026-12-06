"""Canonical source field profiles and sign conventions for FIN-AI modules."""
PROFILES={
 'vendor_statement':['Counterparty','Document Date','Document Number','Document Type','Debit','Credit','Currency','Due Date','Settlement Reference'],
 'ap_ledger':['Counterparty','Document Date','Posting Date','Document Number','Document Type','Debit','Credit','Currency','Due Date','Voucher Number','PO/GRN Reference'],
 'customer_statement':['Counterparty','Document Date','Document Number','Document Type','Debit','Credit','Currency','Due Date','Settlement Reference'],
 'ar_ledger':['Counterparty','Document Date','Posting Date','Document Number','Document Type','Debit','Credit','Currency','Due Date','Voucher Number','Settlement Reference']}
SIGN_OPTIONS={'Debit − Credit':'debit_minus_credit','Credit − Debit':'credit_minus_debit','Amount positive':'amount_positive','Amount negative':'amount_negative'}
