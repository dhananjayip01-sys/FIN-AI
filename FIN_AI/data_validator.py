"""Lightweight financial and structural validations for FIN-AI V1."""
import pandas as pd

def validate_bank(df, metadata):
    issues=[]; work=df.copy()
    for i,r in work.iterrows():
        if pd.isna(r['Date']): issues.append({'Source':'Bank','Row':i+1,'Severity':'Error','Issue':'Invalid or missing transaction date','Comment':'Transaction date is missing or could not be interpreted.'})
        for c in ['Withdrawal','Deposit','Balance']:
            if pd.isna(r[c]): issues.append({'Source':'Bank','Row':i+1,'Severity':'Error','Issue':f'Invalid {c.lower()} amount','Comment':f'{c} amount is not numeric.'})
        if pd.notna(r['Withdrawal']) and r['Withdrawal']<0 or pd.notna(r['Deposit']) and r['Deposit']<0:
            issues.append({'Source':'Bank','Row':i+1,'Severity':'Warning','Issue':'Negative transaction amount','Comment':'Withdrawal and deposit values should be non-negative.'})
        if (r['Withdrawal'] or 0)>0 and (r['Deposit'] or 0)>0:
            issues.append({'Source':'Bank','Row':i+1,'Severity':'Warning','Issue':'Both withdrawal and deposit populated','Comment':'Both withdrawal and deposit are populated for this transaction.'})
    # Running balance and statement closing control.
    prev=metadata.get('opening_balance')
    for i,r in work.iterrows():
        if prev is not None and pd.notna(r['Balance']):
            expected=prev+(r['Deposit'] or 0)-(r['Withdrawal'] or 0)
            if abs(expected-r['Balance'])>0.02:
                issues.append({'Source':'Bank','Row':i+1,'Severity':'Warning','Issue':'Running balance mismatch','Comment':f"Reported balance {r['Balance']:,.2f} differs from expected balance {expected:,.2f}. Verify against the bank statement."})
        prev=r['Balance'] if pd.notna(r['Balance']) else prev
    if metadata.get('opening_balance') is not None and metadata.get('closing_balance') is not None:
        expected=metadata['opening_balance']+work['Deposit'].fillna(0).sum()-work['Withdrawal'].fillna(0).sum()
        if abs(expected-metadata['closing_balance'])>0.02:
            issues.append({'Source':'Bank','Row':'Statement','Severity':'Warning','Issue':'Closing balance mismatch','Comment':f"Calculated closing balance {expected:,.2f} differs from reported closing balance {metadata['closing_balance']:,.2f}."})
    dup=work.duplicated(subset=['Date','Description','Withdrawal','Deposit','Balance'],keep=False)
    for i in work.index[dup]: issues.append({'Source':'Bank','Row':i+1,'Severity':'Warning','Issue':'Potential duplicate transaction','Comment':'Potential duplicate bank transaction identified. Verify before excluding.'})
    return issues

def validate_gl(df):
    issues=[]; work=df.copy()
    for i,r in work.iterrows():
        if pd.isna(r['Date']): issues.append({'Source':'GL','Row':r.get('Source Row',i+2),'Severity':'Error','Issue':'Invalid or missing transaction date','Comment':'GL posting date is missing or could not be interpreted.'})
        for c in ['Debit','Credit']:
            if pd.isna(r[c]): issues.append({'Source':'GL','Row':r.get('Source Row',i+2),'Severity':'Error','Issue':f'Invalid {c.lower()} amount','Comment':f'{c} amount is blank or non-numeric; confirm the source value.'})
            elif r[c]<0: issues.append({'Source':'GL','Row':r.get('Source Row',i+2),'Severity':'Warning','Issue':f'Negative {c.lower()} amount','Comment':f'{c} should be non-negative under the agreed GL convention.'})
        if pd.notna(r['Debit']) and pd.notna(r['Credit']) and r['Debit']>0 and r['Credit']>0:
            issues.append({'Source':'GL','Row':r.get('Source Row',i+2),'Severity':'Warning','Issue':'Both debit and credit populated','Comment':'Both Debit and Credit are populated for this GL transaction.'})
    dup=work.duplicated(subset=['Date','Particulars','Debit','Credit'],keep=False)
    for i in work.index[dup]: issues.append({'Source':'GL','Row':work.loc[i].get('Source Row',i+2),'Severity':'Warning','Issue':'Potential duplicate transaction','Comment':'Potential duplicate GL transaction identified. Verify before excluding.'})
    return issues
