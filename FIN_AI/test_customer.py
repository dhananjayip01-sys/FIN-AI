import pandas as pd
from customer_matcher import reconcile_customer

def test_customer_document_matching():
    s=pd.DataFrame([{'Counterparty':'Northstar Retail','Document Date':'2026-10-01','Document Number':'SI-1','Document Type':'Invoice','Debit':5000,'Credit':0,'Currency':'INR'}])
    ar=pd.DataFrame([{'Counterparty':'Northstar Retail','Document Date':'2026-10-01','Document Number':'SI-1','Document Type':'Invoice','Debit':5000,'Credit':0,'Currency':'INR'}])
    r=reconcile_customer(s,ar)
    assert len(r['matched'])==1 and r['matched'].iloc[0]['Document Number']=='SI-1'

if __name__=='__main__': test_customer_document_matching(); print('PASS: Customer invoice document matching.')
