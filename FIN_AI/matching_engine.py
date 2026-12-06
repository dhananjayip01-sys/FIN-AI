"""Two-stage, one-to-one FIN-AI reconciliation engine."""
from decimal import Decimal
from rapidfuzz import fuzz

AMOUNT_TOLERANCE = 1.00
DATE_TOLERANCE_DAYS = 2
DEFAULT_FUZZY_THRESHOLD = 85
DEFAULT_SCORE_MARGIN = 5


def _amount_close(a, b, tolerance):
    # Decimal avoids binary-float edge cases around the ₹1.00 boundary.
    return abs(Decimal(str(round(float(a), 2))) - Decimal(str(round(float(b), 2)))) <= Decimal(str(tolerance))


def reconcile(bank, gl, amount_tolerance=AMOUNT_TOLERANCE,
              fuzzy_threshold=DEFAULT_FUZZY_THRESHOLD,
              date_tolerance_days=DATE_TOLERANCE_DAYS,
              score_margin=DEFAULT_SCORE_MARGIN):
    """Return matches, manual-review candidates and unmatched transactions.

    Stage 1: exact date, signed amount within tolerance, exact canonical vendor.
    Stage 2: remaining items only; signed amount within tolerance, date window,
             RapidFuzz description score and best-vs-runner-up uniqueness check.
    A transaction is never consumed more than once.
    """
    b = bank.copy().reset_index(drop=True)
    g = gl.copy().reset_index(drop=True)
    b['_used'] = False
    g['_used'] = False
    matches, review = [], []
    next_match_number = 1

    def amount_candidates(bi, pool):
        br = b.loc[bi]
        return [int(gi) for gi in pool.index
                if _amount_close(br['Signed Amount'], g.loc[gi, 'Signed Amount'], amount_tolerance)]

    def make_match(bi, gi, stage, score=None):
        nonlocal next_match_number
        br, gr = b.loc[bi], g.loc[gi]
        amount_diff = round(abs(float(br['Signed Amount']) - float(gr['Signed Amount'])), 2)
        date_diff = abs((br['Match Date'] - gr['Match Date']).days)
        comment = ("Exact date, signed amount within ₹{:.2f} tolerance and normalised vendor identity."
                   .format(amount_tolerance) if stage == 'Stage 1' else
                   f"Signed amount within ₹{amount_tolerance:.2f} tolerance; date difference {date_diff} day(s); "
                   f"description similarity {score:.1f}%. Verify supporting records.")
        matches.append({
            'Match ID': f'M{next_match_number:03d}',
            'Bank Transaction': int(bi) + 1, 'GL Transaction': int(gi) + 1,
            'Bank Ref.': br.get('Reference', br.get('Bank Reference', f'BANK-{bi+1:03d}')) or f'BANK-{bi+1:03d}',
            'GL Ref.': gr.get('Reference', f'GL-{gi+1:04d}') or f'GL-{gi+1:04d}',
            'Date': br['Date'],
            'Signed Amount': br['Signed Amount'],
            'Matching Stage': stage,
            'Match Basis': stage,
            'Bank Date': br['Date'], 'Bank Description': br.get('Original Description', br.get('Description', '')),
            'Bank Cleaned Description': br.get('Cleaned Description', ''),
            'Bank Vendor': br.get('Normalised Vendor', ''),
            'Bank Signed Amount': br['Signed Amount'], 'Bank Balance': br.get('Balance'),
            'GL Date': gr['Date'], 'GL Particulars': gr.get('Original Description', gr.get('Particulars', '')),
            'GL Cleaned Description': gr.get('Cleaned Description', ''),
            'GL Vendor': gr.get('Normalised Vendor', ''), 'GL Signed Amount': gr['Signed Amount'],
            'Amount Difference': amount_diff, 'Date Difference (Days)': date_diff,
            'Description Similarity (%)': round(score, 1) if score is not None else 100.0,
            'Comments': comment,
            'Bank Source Page': br.get('Source Page'), 'GL Source Row': gr.get('Source Row')
        })
        b.at[bi, '_used'] = True
        g.at[gi, '_used'] = True
        next_match_number += 1

    # Stage 1 candidates are evaluated as a complete set before matching. This prevents
    # row-order-dependent matching where multiple bank rows compete for one GL row.
    stage1_candidates = {}
    for bi in b.index:
        pool = g[~g['_used']]
        eligible = []
        for gi in amount_candidates(bi, pool):
            br, gr = b.loc[bi], g.loc[gi]
            if br['Match Date'] == gr['Match Date'] and str(br.get('Normalised Vendor', '')).strip() and \
                    str(br.get('Normalised Vendor', '')).strip() == str(gr.get('Normalised Vendor', '')).strip():
                eligible.append(gi)
        stage1_candidates[int(bi)] = eligible

    # Only mutual one-to-one unique candidates are auto-matched.
    gl_competitors = {}
    for bi, candidates in stage1_candidates.items():
        for gi in candidates:
            gl_competitors.setdefault(gi, []).append(bi)
    for bi, candidates in stage1_candidates.items():
        if len(candidates) == 1 and len(gl_competitors[candidates[0]]) == 1:
            make_match(bi, candidates[0], 'Stage 1')
        elif candidates:
            review.append({
                'Bank Ref.': b.loc[bi].get('Reference', f'BANK-{bi+1:03d}'),
                'Bank Transaction': bi + 1,
                'Candidate GL Refs': ', '.join(str(g.loc[x].get('Reference', f'GL-{x+1:04d}')) for x in candidates),
                'Candidate GL Rows': [int(x) for x in candidates],
                'Best Similarity (%)': 100.0, 'Score Margin': None,
                'Reason': 'Multiple eligible Stage 1 candidates or competing Bank transactions; manual confirmation required.',
                'Suggested Action': 'Verify the source references and confirm the correct one-to-one pairing.'
            })

    # Stage 2: only records not matched or held in Stage 1 review are considered.
    stage1_review_bank = {x['Bank Transaction'] - 1 for x in review}
    stage1_review_gl = {gi for x in review for gi in x['Candidate GL Rows']}
    for bi in b.index[~b['_used']]:
        if int(bi) in stage1_review_bank:
            continue
        br = b.loc[bi]
        pool = g[~g['_used'] & ~g.index.isin(stage1_review_gl)].copy()
        candidates = []
        for gi in amount_candidates(bi, pool):
            gr = g.loc[gi]
            date_diff = abs((br['Match Date'] - gr['Match Date']).days)
            if date_diff > date_tolerance_days:
                continue
            left = str(br.get('Match Description', '')).strip()
            right = str(gr.get('Match Description', '')).strip()
            score = float(fuzz.token_sort_ratio(left, right)) if left and right else 0.0
            candidates.append({'gi': int(gi), 'score': score, 'date_diff': date_diff})
        candidates.sort(key=lambda x: (-x['score'], x['date_diff'], x['gi']))
        if not candidates:
            continue
        best = candidates[0]
        second_score = candidates[1]['score'] if len(candidates) > 1 else None
        margin = best['score'] - second_score if second_score is not None else None
        if best['score'] >= fuzzy_threshold and (margin is None or margin >= score_margin):
            # Ensure no other remaining Bank row has an equally viable claim on this GL row.
            competing_banks = []
            for other_bi in b.index[~b['_used']]:
                if other_bi == bi or int(other_bi) in stage1_review_bank:
                    continue
                other = b.loc[other_bi]
                if not _amount_close(other['Signed Amount'], g.loc[best['gi'], 'Signed Amount'], amount_tolerance):
                    continue
                dd = abs((other['Match Date'] - g.loc[best['gi'], 'Match Date']).days)
                if dd <= date_tolerance_days:
                    other_text = str(other.get('Match Description', '')).strip()
                    candidate_text = str(g.loc[best['gi']].get('Match Description', '')).strip()
                    other_score = fuzz.token_sort_ratio(other_text, candidate_text) if other_text and candidate_text else 0
                    if other_score >= fuzzy_threshold:
                        competing_banks.append((int(other_bi), float(other_score)))
            if not competing_banks:
                make_match(bi, best['gi'], 'Stage 2', best['score'])
                continue
            reason = 'The same GL candidate is also a sufficiently strong candidate for another Bank transaction.'
        elif best['score'] < fuzzy_threshold:
            reason = f"Best candidate similarity {best['score']:.1f}% is below the configured threshold of {fuzzy_threshold}% ."
        else:
            reason = (f"Best candidate ({best['score']:.1f}%) is not sufficiently distinguishable from the next candidate "
                      f"({second_score:.1f}%); score margin {margin:.1f} is below the required {score_margin} points.")
        review.append({
            'Bank Ref.': br.get('Reference', f'BANK-{bi+1:03d}'), 'Bank Transaction': int(bi)+1,
            'Candidate GL Refs': ', '.join(str(g.loc[x['gi']].get('Reference', f"GL-{x['gi']+1:04d}")) for x in candidates),
            'Candidate GL Rows': [x['gi'] for x in candidates],
            'Best Similarity (%)': round(best['score'], 1), 'Score Margin': round(margin, 1) if margin is not None else None,
            'Reason': reason, 'Suggested Action': 'Compare original descriptions, dates, amounts and references before confirming a match.'
        })

    # Keep review-held records out of the pure Bank-only / GL-only exception lists.
    review_bank_indices = {int(x['Bank Transaction']) - 1 for x in review if x.get('Bank Transaction') is not None}
    review_gl_indices = {int(gi) for x in review for gi in x.get('Candidate GL Rows', [])}
    bank_unmatched_mask = (~b['_used']) & (~b.index.isin(review_bank_indices))
    gl_unmatched_mask = (~g['_used']) & (~g.index.isin(review_gl_indices))
    bank_only = b[bank_unmatched_mask].drop(columns=['_used']).copy()
    gl_only = g[gl_unmatched_mask].drop(columns=['_used']).copy()
    # Add explicit identifiers for unmatched transactions where the source has none.
    if not bank_only.empty and 'Reference' not in bank_only:
        bank_only['Reference'] = [f'BANK-{i+1:03d}' for i in bank_only.index]
    if not gl_only.empty and 'Reference' not in gl_only:
        gl_only['Reference'] = [f'GL-{i+1:04d}' for i in gl_only.index]
    return {'matched': matches, 'bank_only': bank_only, 'gl_only': gl_only,
            'manual_review': review, 'config': {'amount_tolerance': amount_tolerance,
            'date_tolerance_days': date_tolerance_days, 'fuzzy_threshold': fuzzy_threshold,
            'score_margin': score_margin}}
