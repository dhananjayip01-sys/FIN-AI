"""Shared structured-data import and normalisation for AP/AR reconciliation."""
from __future__ import annotations
import re
from pathlib import Path
import pandas as pd

ALIASES = {
 'date':'Document Date','document date':'Document Date','invoice date':'Document Date','posting date':'Posting Date',
 'transaction date':'Document Date','due date':'Due Date','invoice number':'Document Number','invoice no':'Document Number',
 'document number':'Document Number','document no':'Document Number','bill no':'Document Number','reference':'Reference',
 'voucher number':'Voucher Number','voucher no':'Voucher Number','particulars':'Description','description':'Description',
 'narration':'Description','details':'Description','vendor':'Counterparty','vendor name':'Counterparty','supplier':'Counterparty',
 'supplier name':'Counterparty','customer':'Counterparty','customer name':'Counterparty','party name':'Counterparty',
 'vendor code':'Counterparty Code','customer code':'Counterparty Code','party code':'Counterparty Code',
 'debit':'Debit','dr':'Debit','credit':'Credit','cr':'Credit','amount':'Amount','currency':'Currency',
 'document type':'Document Type','type':'Document Type','payment reference':'Settlement Reference',
 'receipt reference':'Settlement Reference','utr':'Settlement Reference','cheque number':'Settlement Reference',
 'po reference':'PO/GRN Reference','grn':'PO/GRN Reference','opening balance':'Opening Balance','closing balance':'Closing Balance'
}

def load_table(file, sheet_name=None):
    name = getattr(file, 'name', str(file))
    suffix = Path(name).suffix.lower()
    if suffix in ('.xlsx','.xls'):
        book = pd.ExcelFile(file)
        if sheet_name and sheet_name in book.sheet_names: sheet = sheet_name
        else:
            sheet = next((s for s in book.sheet_names if s.strip().lower() in ('data','statement','ledger','transactions','sheet1')), book.sheet_names[0])
        df = pd.read_excel(book, sheet_name=sheet)
        source = f"{name} | sheet: {sheet}"
    elif suffix == '.csv':
        df = pd.read_csv(file)
        source = name
    else:
        raise ValueError('Vendor/Customer V1 accepts structured .xlsx, .xls and .csv files. PDF/OCR import is not enabled for these modules yet.')
    df = df.dropna(how='all').copy()
    rename = {}
    for col in df.columns:
        key = re.sub(r'\s+',' ',str(col).strip().lower())
        if key in ALIASES: rename[col] = ALIASES[key]
    df = df.rename(columns=rename)
    df['Source File'] = source
    df['Source Row'] = df.index + 2
    return df.reset_index(drop=True), source

def money(v):
    if pd.isna(v) or str(v).strip() in ('','-','—','–'): return 0.0
    s=str(v).strip().replace(',','').replace('₹','').replace('INR','').replace(' ','')
    if s.startswith('(') and s.endswith(')'): s='-'+s[1:-1]
    return round(float(s),2)

def normalise_entries(df, module, source_kind, sign_mode='debit_minus_credit'):
    """Canonical AP/AR sign: positive increases payable/receivable.

    sign_mode is independently selected for each source:
      debit_minus_credit, credit_minus_debit, amount_positive, amount_negative.
    """
    out=df.copy()
    if 'Source Row' not in out: out['Source Row'] = out.index + 2
    if 'Source File' not in out: out['Source File'] = 'In-memory input'
    for col, default in [('Counterparty',''),('Document Number',''),('Document Type','Invoice'),('Description',''),('Reference',''),('Settlement Reference',''),('Currency','INR'),('Debit',0),('Credit',0),('Amount',None),('Document Date',None),('Posting Date',None),('Due Date',None)]:
        if col not in out: out[col]=default
    for col in ('Debit','Credit'):
        out[col]=out[col].map(money)
    if sign_mode == 'debit_minus_credit': signed=out['Debit']-out['Credit']
    elif sign_mode == 'credit_minus_debit': signed=out['Credit']-out['Debit']
    elif sign_mode == 'amount_positive': signed=out['Amount'].map(money) if out['Amount'].notna().any() else out['Debit']+out['Credit']
    elif sign_mode == 'amount_negative': signed=-(out['Amount'].map(money) if out['Amount'].notna().any() else out['Debit']+out['Credit'])
    else: raise ValueError('Unknown sign mapping.')
    out['Canonical Amount']=signed.round(2)
    out['Document Date']=pd.to_datetime(out['Document Date'],errors='coerce',dayfirst=True)
    out['Posting Date']=pd.to_datetime(out['Posting Date'],errors='coerce',dayfirst=True)
    out['Due Date']=pd.to_datetime(out['Due Date'],errors='coerce',dayfirst=True)
    out['Counterparty Key']=out['Counterparty'].fillna('').astype(str).str.upper().str.replace(r'[^A-Z0-9]+',' ',regex=True).str.strip()
    out['Document Key']=out['Document Number'].fillna('').astype(str).str.upper().str.replace(r'[^A-Z0-9]','',regex=True)
    out['Document Type Key']=out['Document Type'].fillna('Invoice').astype(str).str.upper().str.strip()
    out['Currency']=out['Currency'].fillna('INR').astype(str).str.upper().str.strip()
    out['Source ID']=[f'{source_kind[:3].upper()}-{i+1:05d}' for i in range(len(out))]
    out['Module']=module
    out['Source Side']=source_kind
    return out

def validate_entries(df, label):
    issues=[]
    for i,r in df.iterrows():
        if not r['Counterparty Key']: issues.append({'Source':label,'Row':r['Source Row'],'Severity':'Error','Issue':'Missing counterparty','Comment':'Identify the vendor/customer before reconciliation.'})
        if pd.isna(r['Document Date']): issues.append({'Source':label,'Row':r['Source Row'],'Severity':'Warning','Issue':'Missing/invalid document date','Comment':'Check date mapping and source value.'})
        if r['Currency']=='': issues.append({'Source':label,'Row':r['Source Row'],'Severity':'Error','Issue':'Missing currency','Comment':'Currency is required for safe comparison.'})
        if r['Canonical Amount'] < 0 and r['Debit']>=0 and r['Credit']>=0:
            pass
    # Keep the duplicate mask aligned to the full DataFrame. Applying a mask
    # created after filtering directly to df.index causes a length mismatch.
    eligible = df['Document Key'].ne('')
    dup = pd.Series(False, index=df.index)
    dup.loc[eligible] = df.loc[eligible].duplicated(
        ['Counterparty Key', 'Document Type Key', 'Document Key', 'Currency'],
        keep=False
    ).to_numpy()
    for i in df.index[dup]:
        issues.append({'Source':label,'Row':df.loc[i,'Source Row'],'Severity':'Warning','Issue':'Potential duplicate document','Comment':'Duplicate key detected; verify before accepting a match.'})
    return issues
