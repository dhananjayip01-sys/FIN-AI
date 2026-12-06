# FIN-AI V3 — Reporting and demonstration-data update

## Reporting changes
- Added `Reconciliation Status` and `FIN-AI Comments` as the final two columns in Bank, Vendor and Customer source-data worksheets.
- Added conditional formatting for Matched, Requires Your Review, Not Matched and Data Issue statuses, including the comments column.
- Standardised user-facing labels and exception worksheet names.
- Added report-generation timestamps to the Summary worksheets.
- Improved Vendor/Customer reports with matched amount/date differences, allocation suggestions and session-confirmed allocation details.
- Kept original imported business fields in AP/AR source tabs while removing internal matching keys from the user-facing source worksheets.

## Demonstration data
- Integrated the separate 125-row Vendor and Customer demonstration workbooks into the main project.
- Vendor counterparty remains Aarav Office Supplies; Customer counterparty remains Northstar Retail.
- Set the embedded Vendor and Customer sample sign mapping to Credit − Debit, matching the supplied sample workbooks.

## Correctness and hardening
- Fixed duplicate-document validation mask alignment in `reconciliation_common.py`, preventing the 124-versus-125 Boolean-index length error.
- Added regression coverage for report tabs, status/comments columns, conditional formatting and 125-row AP/AR samples.

## Limitations retained
- AP/AR PDF/OCR ingestion, persistent audit history, ERP posting and full accounting allocation workflows remain outside this demo version.
