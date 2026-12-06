import pandas as pd
from vendor_matcher import reconcile_vendor

def test_vendor_document_matching_and_exceptions():
    statement=pd.DataFrame([
      {'Counterparty':'Aarav Supplies','Document Date':'2026-10-01','Document Number':'INV-101','Document Type':'Invoice','Credit':1000,'Debit':0,'Currency':'INR'},
      {'Counterparty':'Aarav Supplies','Document Date':'2026-10-02','Document Number':'CN-02','Document Type':'Credit Note','Credit':0,'Debit':100,'Currency':'INR'},
      {'Counterparty':'Aarav Supplies','Document Date':'2026-10-03','Document Number':'INV-ONLY-S','Document Type':'Invoice','Credit':200,'Debit':0,'Currency':'INR'},
    ])
    ap=pd.DataFrame([
      {'Counterparty':'Aarav Supplies','Document Date':'2026-10-01','Document Number':'INV-101','Document Type':'Invoice','Credit':1000,'Debit':0,'Currency':'INR'},
      {'Counterparty':'Aarav Supplies','Document Date':'2026-10-02','Document Number':'CN-02','Document Type':'Credit Note','Credit':0,'Debit':100,'Currency':'INR'},
      {'Counterparty':'Aarav Supplies','Document Date':'2026-10-04','Document Number':'INV-ONLY-AP','Document Type':'Invoice','Credit':300,'Debit':0,'Currency':'INR'},
    ])
    r=reconcile_vendor(statement,ap)
    assert len(r['matched'])==2
    assert len(r['statement_only'])==1 and len(r['ledger_only'])==1

if __name__=='__main__': test_vendor_document_matching_and_exceptions(); print('PASS: Vendor invoice/credit-note matches and side-only exceptions.')
