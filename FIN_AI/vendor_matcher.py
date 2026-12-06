"""Vendor statement vs AP ledger document matching."""
from reconciliation_common import normalise_entries
from rapidfuzz import fuzz
import pandas as pd

def reconcile_vendor(statement, ap, statement_sign='credit_minus_debit', ledger_sign='debit_minus_credit', amount_tolerance=0.01):
    s=normalise_entries(statement,'Vendor','Vendor Statement',statement_sign)
    a=normalise_entries(ap,'Vendor','Company AP Ledger',ledger_sign)
    return _match(s,a,amount_tolerance)

def _match(left,right,tol):
    used_l=set(); used_r=set(); matches=[]; review=[]
    # Document-key matching is preferred; document type/currency/amount must also agree.
    for i,x in left.iterrows():
        if not x['Document Key']: continue
        cand=[]
        for j,y in right.iterrows():
            if j in used_r: continue
            if x['Counterparty Key']==y['Counterparty Key'] and x['Document Key']==y['Document Key'] and x['Document Type Key']==y['Document Type Key'] and x['Currency']==y['Currency'] and abs(abs(x['Canonical Amount'])-abs(y['Canonical Amount']))<=tol:
                cand.append(j)
        if len(cand)==1:
            j=cand[0]; used_l.add(i); used_r.add(j); matches.append(_record(x,right.loc[j],'Document reference'))
        elif len(cand)>1: review.append({'Statement ID':x['Source ID'],'Candidate Ledger IDs':', '.join(right.loc[cand,'Source ID']),'Reason':'Multiple exact document candidates; manual review required.'})
    # Candidate-only suggestions are not automatically matched.
    for i,x in left.iterrows():
        if i in used_l: continue
        candidates=[]
        for j,y in right.iterrows():
            if j in used_r or x['Counterparty Key']!=y['Counterparty Key'] or x['Currency']!=y['Currency']: continue
            if abs(abs(x['Canonical Amount'])-abs(y['Canonical Amount']))<=tol:
                dd=abs((x['Document Date']-y['Document Date']).days) if pd.notna(x['Document Date']) and pd.notna(y['Document Date']) else 9999
                score=fuzz.token_sort_ratio(str(x['Description']),str(y['Description']))
                if dd<=7 and score>=85: candidates.append((j,score,dd))
        if candidates:
            candidates.sort(key=lambda z:(-z[1],z[2])); review.append({'Statement ID':x['Source ID'],'Candidate Ledger IDs':', '.join(right.loc[[z[0] for z in candidates],'Source ID']),'Reason':'Reference unavailable; candidate similarity requires human confirmation.'})
    lonly=left[~left.index.isin(used_l)].copy(); ronly=right[~right.index.isin(used_r)].copy()
    return {'statement':left,'ledger':right,'matched':pd.DataFrame(matches),'review':pd.DataFrame(review),'statement_only':lonly,'ledger_only':ronly,'allocations':pd.DataFrame()}

def _record(x,y,basis):
    return {'Statement ID':x['Source ID'],'Ledger ID':y['Source ID'],'Counterparty':x['Counterparty'],'Document Number':x['Document Number'],'Document Type':x['Document Type'],'Statement Amount':x['Canonical Amount'],'Ledger Amount':y['Canonical Amount'],'Currency':x['Currency'],'Match Basis':basis,'Statement Source Row':x['Source Row'],'Ledger Source Row':y['Source Row']}
