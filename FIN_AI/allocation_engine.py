"""Controlled AP/AR settlement allocation helpers. Suggestions never post automatically."""
import pandas as pd

def propose_reference_allocations(entries, module):
    """Suggest allocations only for invoice keys explicitly named in a settlement reference.

    Suggestions are created within the same source statement/ledger and must be
    user-confirmed. No FIFO, amount-only or cross-counterparty allocation occurs.
    """
    invoice_mask=entries['Document Type Key'].str.contains('INVOICE|BILL',case=False,regex=True) & (entries['Canonical Amount']>0)
    settle_mask=entries['Document Type Key'].str.contains('PAYMENT|RECEIPT|SETTLEMENT',case=False,regex=True) & (entries['Canonical Amount']<0)
    invoices=entries[invoice_mask]
    settlements=entries[settle_mask]
    remaining={r['Source ID']:float(r['Canonical Amount']) for _,r in invoices.iterrows()}
    rows=[]
    for _,p in settlements.iterrows():
        ref=''.join(ch for ch in str(p.get('Settlement Reference','') or '').upper() if ch.isalnum())
        if not ref: continue
        available=abs(float(p['Canonical Amount']))
        eligible=invoices[(invoices['Counterparty Key']==p['Counterparty Key']) &
                          (invoices['Currency']==p['Currency']) &
                          (invoices['Source Side']==p['Source Side'])]
        for _,inv in eligible.iterrows():
            key=str(inv['Document Key'])
            outstanding=remaining.get(inv['Source ID'],0.0)
            if not key or key not in ref or outstanding<=0 or available<=0: continue
            amount=round(min(available,outstanding),2)
            if amount<=0: continue
            rows.append({'Module':module,'Settlement ID':p['Source ID'],'Invoice ID':inv['Source ID'],
                         'Source Side':p['Source Side'],'Counterparty':p['Counterparty'],
                         'Invoice Number':inv['Document Number'],'Settlement Reference':p['Settlement Reference'],
                         'Suggested Amount':amount,'Currency':p['Currency'],'Status':'Pending confirmation',
                         'Reason':'Invoice number explicitly present in the settlement reference.'})
            available=round(available-amount,2); remaining[inv['Source ID']]=round(outstanding-amount,2)
    return pd.DataFrame(rows)

def validate_allocations(allocations, entries):
    if allocations is None or allocations.empty: return []
    issues=[]
    for sid,g in allocations.groupby('Settlement ID'):
        src=entries.loc[entries['Source ID']==sid]
        if src.empty: issues.append(f'Unknown settlement {sid}.'); continue
        if g['Allocated Amount'].sum() > abs(float(src.iloc[0]['Canonical Amount']))+0.005: issues.append(f'{sid}: allocations exceed settlement amount.')
    for iid,g in allocations.groupby('Invoice ID'):
        src=entries.loc[entries['Source ID']==iid]
        if src.empty: issues.append(f'Unknown invoice {iid}.'); continue
        if g['Allocated Amount'].sum() > float(src.iloc[0]['Canonical Amount'])+0.005: issues.append(f'{iid}: allocations exceed invoice amount.')
    if (allocations['Allocated Amount']<0).any(): issues.append('Allocation amounts must be non-negative.')
    return issues
