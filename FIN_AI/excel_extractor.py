"""Read and standardise the General Ledger worksheet."""
import pandas as pd

ALIASES={'date':'Date','posting date':'Date','particulars':'Particulars','description':'Particulars','narration':'Particulars','debit':'Debit','dr':'Debit','credit':'Credit','cr':'Credit','reference':'Reference','voucher number':'Reference','voucher no':'Reference'}

def extract_gl_excel(file_or_path, sheet_name=None):
    xls=pd.ExcelFile(file_or_path)
    if sheet_name and sheet_name in xls.sheet_names: chosen=sheet_name
    elif 'General Ledger' in xls.sheet_names: chosen='General Ledger'
    else:
        candidates=[]
        for s in xls.sheet_names:
            cols=[str(c).strip().lower() for c in pd.read_excel(xls,sheet_name=s,nrows=0).columns]
            if {'date','debit','credit'}.issubset(set(cols)) and any(c in cols for c in ['particulars','description','narration']): candidates.append(s)
        if len(candidates)==1: chosen=candidates[0]
        elif len(candidates)>1: raise ValueError('More than one possible General Ledger sheet found. Please select the correct worksheet.')
        else: raise ValueError('Could not identify a General Ledger worksheet. Please provide Date, Particulars, Debit and Credit columns.')
    raw=pd.read_excel(xls,sheet_name=chosen)
    rename={c:ALIASES.get(str(c).strip().lower()) for c in raw.columns if ALIASES.get(str(c).strip().lower())}
    df=raw.rename(columns=rename).copy()
    required=['Date','Particulars','Debit','Credit']
    missing=[c for c in required if c not in df.columns]
    if missing: raise ValueError('Missing mandatory GL column(s): '+', '.join(missing))
    if 'Reference' not in df.columns: df['Reference']=''
    df=df.dropna(how='all').copy()
    df['Source Row']=df.index+2
    df['Date']=pd.to_datetime(df['Date'],errors='coerce',dayfirst=True)
    raw_debit=df['Debit'].copy(); raw_credit=df['Credit'].copy()
    df['Debit']=pd.to_numeric(raw_debit,errors='coerce')
    df['Credit']=pd.to_numeric(raw_credit,errors='coerce')
    # A genuinely blank side is zero when the other side has a value.
    blank_debit=raw_debit.isna() & raw_credit.notna()
    blank_credit=raw_credit.isna() & raw_debit.notna()
    df.loc[blank_debit,'Debit']=0.0
    df.loc[blank_credit,'Credit']=0.0
    return df.reset_index(drop=True), {'sheet':chosen,'transactions_extracted':len(df),'worksheets':xls.sheet_names}
