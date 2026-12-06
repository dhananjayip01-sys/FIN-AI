"""Prepare exception tables and readable reason comments."""
import pandas as pd


def prepare_exceptions(result):
    bank = result['bank_only'].copy()
    gl = result['gl_only'].copy()
    if not bank.empty:
        bank['Comments'] = 'Not matched — No corresponding General Ledger transaction was identified. Review the date, amount and description.'
    if not gl.empty:
        gl['Comments'] = 'Not matched — No corresponding Bank Statement transaction was identified. Review the date, amount and description.'
    review_rows = []
    for item in result['manual_review']:
        review_rows.append({
            'Bank Ref.': item.get('Bank Ref.'),
            'Bank Transaction': item.get('Bank Transaction'),
            'Candidate GL Refs': item.get('Candidate GL Refs', ''),
            'Best Similarity (%)': item.get('Best Similarity (%)'),
            'Score Margin': item.get('Score Margin'),
            'Reason': item.get('Reason'),
            'Suggested Action': item.get('Suggested Action')
        })
    return bank, gl, pd.DataFrame(review_rows)
