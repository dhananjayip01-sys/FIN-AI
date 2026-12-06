"""Small smoke test for the embedded FIN-AI V1 benchmark."""
from pdf_extractor import extract_bank_pdf
from excel_extractor import extract_gl_excel
from data_validator import validate_bank, validate_gl
from data_cleaner import clean_bank, clean_gl
from matching_engine import reconcile

bank,bmeta=extract_bank_pdf('sample_data/sample_bank_statement.pdf')
gl,gmeta=extract_gl_excel('sample_data/sample_company_general_ledger.xlsx')
assert len(bank)==90 and len(gl)==90
issues=validate_bank(bank,bmeta)+validate_gl(gl)
assert not issues, issues
result=reconcile(clean_bank(bank),clean_gl(gl))
assert len(result['matched'])==80
assert sum(x['Matching Stage']=='Stage 1' for x in result['matched'])==70
assert sum(x['Matching Stage']=='Stage 2' for x in result['matched'])==10
assert len(result['bank_only'])==10 and len(result['gl_only'])==10
print('PASS: 90 bank + 90 GL; 70 Stage 1; 10 Stage 2; 10 Bank-only; 10 GL-only; no sample validation issues.')
