import pandas as pd
from allocation_engine import validate_allocations, propose_reference_allocations
from reconciliation_common import normalise_entries

def test_allocation_caps():
    entries=pd.DataFrame([{'Source ID':'SET-1','Canonical Amount':-100.0},{'Source ID':'INV-1','Canonical Amount':80.0}])
    good=pd.DataFrame([{'Settlement ID':'SET-1','Invoice ID':'INV-1','Allocated Amount':80.0}])
    bad=pd.DataFrame([{'Settlement ID':'SET-1','Invoice ID':'INV-1','Allocated Amount':110.0}])
    assert validate_allocations(good,entries)==[]
    assert validate_allocations(bad,entries)

def test_explicit_bulk_reference_proposals():
    source=pd.DataFrame([
      {'Counterparty':'A','Document Date':'2026-10-01','Document Number':'INV-1','Document Type':'Invoice','Credit':40,'Debit':0},
      {'Counterparty':'A','Document Date':'2026-10-02','Document Number':'INV-2','Document Type':'Invoice','Credit':35,'Debit':0},
      {'Counterparty':'A','Document Date':'2026-10-03','Document Number':'INV-3','Document Type':'Invoice','Credit':50,'Debit':0},
      {'Counterparty':'A','Document Date':'2026-10-10','Document Number':'PAY-1','Document Type':'Payment','Credit':0,'Debit':100,'Settlement Reference':'INV-1, INV-2, INV-3'},
    ])
    normal=normalise_entries(source,'Vendor','Vendor Statement','credit_minus_debit')
    proposed=propose_reference_allocations(normal,'Vendor')
    assert proposed['Suggested Amount'].tolist()==[40.0,35.0,25.0]

if __name__=='__main__':
    test_allocation_caps(); test_explicit_bulk_reference_proposals()
    print('PASS: Allocation upper-bound controls and explicit bulk-reference allocation proposals.')
