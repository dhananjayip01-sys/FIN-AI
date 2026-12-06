# FIN-AI deployment notes

## Current integration status
This package includes the Gemini 4 Hydrogen API adapter (`gemini-4-hydrogen`) using Google's `google-genai` Python SDK. Configure `GEMINI_API_KEY` in Streamlit Community Cloud > App settings > Secrets. `GEMINI_MODEL` is optional and defaults to `gemini-4-hydrogen`.

AI is optional. Bank, Vendor and Customer reconciliation continue to work without a Gemini key. The AI panel requires explicit user confirmation before sending reconciliation context to Gemini. The user should only approve synthetic, anonymised or organisation-approved data.

The app's upload controls and reconciliation settings are in the main page rather than the sidebar, and the layout includes responsive styling for narrow Android/iOS screens. The mobile interface has been code-reviewed and tested at the component/layout level; it has not been physically verified on every Android device/browser combination.

## Deploy with Streamlit Community Cloud
1. Create a GitHub repository and upload the contents of this folder (the `app.py` file must be at the repository root).
2. Ensure `.streamlit/secrets.toml` and `.env` are not committed.
3. In Streamlit Community Cloud, create an app from the repository, set the main file path to `app.py`, and select Python 3.12 in Advanced settings if the option is shown.
4. In the app settings, add the secrets expected by the current code.
5. In App settings > Secrets, add:
   ```toml
   GEMINI_API_KEY = "your_new_gemini_api_key"
   GEMINI_MODEL = "gemini-4-hydrogen"
   ```
6. Deploy and test each module using only the included synthetic sample data. Open the app on an Android phone and test upload, reconciliation, tables and report downloads.

## Security
The original uploaded archive contained a populated `.streamlit/secrets.toml`. That file has deliberately been excluded from this deployment package. Revoke any credential that was present in that file and create a replacement. Never commit credentials. Do not reuse the previously exposed key.

## Limitations
This is a portfolio/demo prototype, not production accounting software. Do not upload confidential company or customer financial data. Streamlit Community Cloud resources may sleep or restart, and session state is not a persistent audit database.
