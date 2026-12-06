# FIN-AI — Integrated Financial Reconciliation Platform (AI-Enabled V4)

FIN-AI is a compact Streamlit demonstration of three finance reconciliation workflows:

1. **Bank Reconciliation** — Bank Statement PDF vs Company General Ledger.
2. **Vendor Reconciliation (AP)** — Vendor Statement vs Company AP Ledger.
3. **Customer Reconciliation (AR)** — Customer Statement vs Company AR Ledger.

The module selector is the first step in the interface. Each module then displays its own inputs, accounting sign mapping, reconciliation results and Excel working paper.

## Optional AI features

FIN-AI includes an optional AI intelligence layer. The existing Bank, Vendor (AP), and Customer (AR) extraction, validation, matching, allocation and report workflows remain deterministic and continue to work when AI is not configured.

AI capabilities:
- **Intelligent column mapping:** asks the model to suggest mappings from uploaded source headings to canonical finance fields. Suggestions are advisory and do not rename columns or alter reconciliation inputs.
- **Anomaly screening:** uses transparent median/MAD or IQR outlier screening and duplicate-key checks. These are review signals, not fraud findings.
- **Exception intelligence:** generates evidence-grounded explanations and suggested investigation steps for current reconciliation exceptions.
- **Ask FIN-AI:** answers questions using a bounded summary of the currently selected reconciliation, validation observations and anomaly signals.
- **AI Insights workbook:** appends a clearly labelled AI Insights worksheet to the existing report after an AI analysis has been generated.

### Configure Google Gemini (optional)

1. Create a Gemini API key in Google AI Studio.
2. Install dependencies using `pip install -r requirements.txt`.
3. Set `GEMINI_API_KEY` as an environment variable, or add it to `.streamlit/secrets.toml` locally / Streamlit Community Cloud App settings > Secrets.
4. Set `GEMINI_MODEL` to `gemini-4-hydrogen` (the default) if you want to override the model.
5. Restart Streamlit. AI actions are user-triggered; no AI request is made automatically during reconciliation.

The Gemini 4 Hydrogen API model identifier is `gemini-4-hydrogen`. API access, free-tier eligibility, rate limits and quotas are controlled by Google and can vary by project/account. Check the current Google AI Studio rate-limit page before relying on free access. A free tier does not mean unlimited use.

Never commit your real API key or include it in a shared ZIP. Do not upload confidential financial data to an external model unless your organisation has approved that use. The AI payload is bounded to a limited number of exception rows and masks common account/contact/tax identifier fields, but users should still review data-sharing requirements before enabling the API. The consent checkbox is a user control, not a substitute for an organisation's data-security approval.

If no API key is configured, all three reconciliation workflows continue to work. Statistical anomaly screening remains available; AI mapping, exception explanations and conversational Q&A remain disabled until Gemini is configured. Before any Gemini request, the user must confirm that the data is synthetic, anonymised, or approved for processing by Google Gemini. A connection-test button is provided inside the AI panel.

**Control principle:** AI does not change a match status, approve an allocation, create an accounting entry, post to an ERP, or make a payment. All AI output is advisory and must be checked against source documents.

## Run locally

Recommended: Python 3.11 or newer (Python 3.12 is a suitable Streamlit Community Cloud choice).

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

## Demo mode and sample data

Each module has **Use embedded sample data** enabled by default.

- Bank: `sample_data/sample_bank_statement.pdf` and `sample_data/sample_company_general_ledger.xlsx`
- Vendor: `sample_data/sample_vendor_statement.xlsx` and `sample_data/sample_company_ap_ledger.xlsx`
- Customer: `sample_data/sample_customer_statement.xlsx` and `sample_data/sample_company_ar_ledger.xlsx`

The Vendor and Customer workbooks each contain 125 statement rows and 125 company-ledger rows. Each module keeps one consistent counterparty name throughout: Aarav Office Supplies (Vendor) and Northstar Retail (Customer). The data deliberately includes exact matches, amount variances, statement-only and ledger-only documents, currency differences, document-type differences, date differences, a similarity-review candidate and payment/receipt settlement references. These are synthetic demo datasets, not real company records.

## Supported uploads

| Module | Inputs |
|---|---|
| Bank | Bank Statement PDF + General Ledger Excel |
| Vendor | Vendor Statement Excel/CSV + AP Ledger Excel/CSV |
| Customer | Customer Statement Excel/CSV + AR Ledger Excel/CSV |

The AP/AR importer supports structured Excel/CSV with recognised column headings. It does **not** currently parse arbitrary AP/AR PDF layouts or scanned PDFs/OCR. The Bank PDF extractor is bank-layout-specific.

For AP/AR uploads, canonical fields include Counterparty, Document Date, Document Number, Document Type, Debit, Credit and Currency. Common aliases such as Vendor Name, Customer Name, Invoice Number, Particulars, Payment Reference and UTR are recognised. If your source has non-standard headers, rename the columns before upload.

## Accounting sign mapping

AP/AR canonical amount convention:

- Positive = increase in payable (Vendor) or receivable (Customer).
- Negative = decrease in payable or receivable.

The statement and company-ledger sign mappings are independently configurable. Do not assume that Debit/Credit have the same economic meaning in every source. Confirm the selected mapping against the source statement and ledger before relying on results.

Supplied demo defaults:
- Vendor statement and AP ledger: Credit − Debit.
- Customer statement and AR ledger: Credit − Debit.

The embedded sample workbooks are prepared for these mappings. For uploaded files, verify each source independently; these defaults are not universal accounting rules.

## Matching and allocation behaviour

- Bank uses its original two-stage matching workflow. The supplied benchmark expects 90 bank rows, 90 GL rows, 70 direct matches, 10 description-assisted matches, 10 Bank-only and 10 GL-only.
- Vendor/Customer exact matching uses counterparty, document type, normalised document number, currency and amount.
- Similarity candidates are review-only; they are not automatically accepted.
- Source tabs in all three reports preserve the imported fields and append `Reconciliation Status` and `FIN-AI Comments`, with conditional formatting for Matched, Requires Your Review, Not Matched and Data Issue.
- Reports use business-friendly worksheet names and labels, include report-generation time, and provide separate review/exception tabs.
- Vendor/Customer reports include matched amount and date differences plus an Allocation Details tab showing suggestions and session-confirmed allocations.
- Allocation suggestions are created only when an invoice number is explicitly present in a payment/receipt reference. They require user confirmation and are not accounting postings.
- No FIFO or amount-only allocation is inferred.

## Tests

Run from the project directory:

```bash
python test_finai.py
python test_vendor.py
python test_customer.py
python test_allocation.py
python test_demo_samples.py
python test_reports.py
python test_ai_features.py
```

## Important prototype limitations

This is a LinkedIn/demo-oriented decision-support prototype, not production accounting software.

- AP/AR opening and closing balance roll-forward controls are not fully implemented.
- TDS, GST, retention, FX, commercial deductions, disputes and cut-off differences are not independently reconciled end-to-end.
- Allocation suggestions are reference-driven and limited; they are not a full many-to-many allocation workbench or remittance parser.
- Allocation confirmations and review state are session-level only. No persistent database or immutable audit history is included.
- No ERP integration, automatic journal posting, user access control or multi-user workflow is included.
- Scanned statement OCR is not included.
- Always verify source mappings, signs and reconciliation outcomes with finance-approved test data before operational use.

## Project structure

- `app.py` — module-first Streamlit interface, tutorial and optional AI Insights panel.
- `ai_service.py` — optional Google Gemini API adapter with graceful no-key behaviour.
- `ai_data_mapper.py` — advisory source-column mapping.
- `anomaly_detector.py` — deterministic statistical and duplicate screening.
- `ai_exception_analyser.py`, `ai_assistant.py` — exception explanations and grounded Q&A.
- `ai_prompts.py`, `ai_schemas.py`, `ai_utils.py` — prompt guardrails, response contracts and bounded/redacted context.
- `ai_report.py` — appends AI Insights to existing Excel working papers.
- `pdf_extractor.py`, `excel_extractor.py` — original Bank extraction.
- `data_validator.py`, `data_cleaner.py`, `matching_engine.py` — original Bank validation and matching.
- `report_generator.py` — Bank Excel report.
- `reconciliation_common.py`, `input_profiles.py` — shared AP/AR import and normalisation.
- `vendor_matcher.py`, `customer_matcher.py` — independent AP/AR matchers.
- `allocation_engine.py` — constrained explicit-reference allocation suggestions.
- `ap_ar_report.py` — AP/AR Excel working papers.
- `sample_data/` — embedded demo inputs.
- `test_*.py` — regression and module tests.
