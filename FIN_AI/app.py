"""FIN-AI integrated Streamlit application.

Module selection is the entry point. Bank matching remains on the original
Bank V5 pipeline; Vendor and Customer use independent AP/AR engines.
"""
from pathlib import Path
import streamlit as st
import pandas as pd

from pdf_extractor import extract_bank_pdf
from excel_extractor import extract_gl_excel
from data_validator import validate_bank, validate_gl
from data_cleaner import clean_bank, clean_gl
from matching_engine import reconcile
from report_generator import build_report
from reconciliation_common import load_table, normalise_entries, validate_entries
from vendor_matcher import reconcile_vendor
from customer_matcher import reconcile_customer
from allocation_engine import propose_reference_allocations, validate_allocations
from ap_ar_report import build_ap_ar_report
from input_profiles import SIGN_OPTIONS
from ai_service import AIService, AIConfigurationError, AIServiceError
from ai_data_mapper import suggest_column_mappings
from anomaly_detector import detect_anomalies
from ai_exception_analyser import analyse_exceptions
from ai_assistant import answer_reconciliation_question
from ai_report import append_ai_insights

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_DIR = BASE_DIR / "sample_data"

st.set_page_config(page_title="FIN-AI | Financial Reconciliation", page_icon="📊", layout="wide")

st.markdown("""
<style>
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2rem;
}


/* Reconciliation Overview - dark KPI cards */
div[data-testid="stMetric"] {
    background-color: #000000 !important;
    border: 1px solid #444444 !important;
    padding: 14px 16px !important;
    border-radius: 10px !important;
}

/* KPI labels */
div[data-testid="stMetric"] [data-testid="stMetricLabel"],
div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}

/* KPI values */
div[data-testid="stMetric"] [data-testid="stMetricValue"],
div[data-testid="stMetric"] [data-testid="stMetricValue"] div {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}

/* KPI delta text */
div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}


/* Delta text, if displayed */
div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
    opacity: 1 !important;
}

.module-note {
    color: #64748b;
    font-size: .92rem;
}

/* Phone-first spacing and wrapping for Android/iOS screens. */
@media (max-width: 768px) {
    .block-container {
        padding-top: .8rem !important;
        padding-left: .85rem !important;
        padding-right: .85rem !important;
        padding-bottom: 1.5rem !important;
    }
    h1 { font-size: 1.8rem !important; }
    h2 { font-size: 1.45rem !important; }
    h3 { font-size: 1.2rem !important; }
    div[data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: .55rem !important;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
        min-width: min(100%, 145px) !important;
        flex: 1 1 145px !important;
    }
    div[data-testid="stMetric"] {
        padding: 10px 11px !important;
        min-height: 84px;
    }
    div[data-testid="stMetric"] [data-testid="stMetricLabel"] {
        font-size: .78rem !important;
        line-height: 1.2 !important;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        font-size: 1.35rem !important;
    }
    div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {
        max-width: 100% !important;
    }
    div[data-testid="stFileUploader"] section { padding: .7rem !important; }
    div[data-testid="stRadio"] > div[role="radiogroup"] {
        flex-wrap: wrap !important;
        gap: .45rem .8rem !important;
    }
    .tutorial-card {
        width: 94vw !important;
        max-height: 78dvh !important;
        padding: 20px 17px 76px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.st-key-tutorial_previous) {
        flex-wrap: nowrap !important;
        width: min(315px, 88vw) !important;
        gap: 5px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.st-key-tutorial_previous) > div[data-testid="column"] {
        min-width: 0 !important;
        flex: 1 1 0 !important;
    }
}
</style>
""", unsafe_allow_html=True)


# ------------------------- First-time user tutorial -------------------------
TUTORIAL_SLIDES = [
    {
        "eyebrow": "WELCOME TO FIN-AI",
        "title": "Your financial reconciliation assistant",
        "body": "Compare financial records, identify differences and prepare clear reconciliation working papers.",
        "points": ["Bank reconciliation", "Vendor statement vs AP ledger", "Customer statement vs AR ledger"],
        "icon": "✦",
    },
    {
        "eyebrow": "STEP 01 · PROVIDE YOUR DATA",
        "title": "Start with your source documents",
        "body": "Choose a reconciliation module, use the sample files or upload your own supported documents.",
        "points": ["Bank: PDF statement + GL Excel", "Vendor: statement + AP ledger", "Customer: statement + AR ledger"],
        "icon": "◉",
    },
    {
        "eyebrow": "STEP 02 · PREPARE THE DATA",
        "title": "Extraction and validation",
        "body": "FIN-AI extracts transaction details and checks the data before comparing records. Potential data-quality issues are highlighted.",
        "points": ["Extract dates, descriptions and amounts", "Validate key fields and financial consistency", "Standardise records for comparison"],
        "icon": "⌁",
    },
    {
        "eyebrow": "STEP 03 · RECONCILE",
        "title": "Find matching transactions",
        "body": "FIN-AI first looks for direct matches, then uses description similarity to identify additional possible matches. Uncertain cases are kept for human review.",
        "points": ["Direct Match: date, counterparty and amount", "Description-Assisted Match: similar details within configured tolerances", "Each transaction can be matched only once"],
        "icon": "⇄",
    },
    {
        "eyebrow": "STEP 04 · REVIEW & REPORT",
        "title": "Understand the results",
        "body": "Review matched items, transactions requiring attention and unmatched exceptions. Download the Excel working paper for follow-up.",
        "points": ["Review explanations and validation observations", "Investigate unmatched transactions", "Download the reconciliation report"],
        "icon": "✓",
    },
]


def render_tutorial():
    total = len(TUTORIAL_SLIDES)
    index = st.session_state.get("tutorial_slide", 0)
    slide = TUTORIAL_SLIDES[index]

    st.markdown("""
    <style>
    /* Keep the real FIN-AI page visible behind a soft, full-screen overlay. */
    .tutorial-backdrop {
        position: fixed;
        inset: 0;
        z-index: 9990;
        background: rgba(0, 0, 0, .58);
        -webkit-backdrop-filter: blur(7px);
        backdrop-filter: blur(7px);
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 20px;
    }
    .tutorial-card {
        box-sizing: border-box;
        width: min(620px, 92vw);
        max-height: 82vh;
        overflow-y: auto;
        background: #080808;
        border: 1px solid #343434;
        border-radius: 20px;
        padding: 28px 34px 72px;
        color: #f5f5f5;
        box-shadow: 0 18px 55px rgba(0,0,0,.42);
        position: relative;
    }
    .tutorial-eyebrow {
        color: #a3a3a3;
        letter-spacing: 1.7px;
        font-size: 10px;
        font-weight: 700;
        text-align: center;
    }
    .tutorial-icon {
        width: 58px;
        height: 58px;
        border-radius: 50%;
        border: 1px solid #4a4a4a;
        background: #151515;
        color: #f5f5f5;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 25px;
        margin: 17px auto 15px;
    }
    .tutorial-title {
        color: #fff;
        text-align: center;
        font-size: clamp(20px, 2.5vw, 25px);
        font-weight: 650;
        line-height: 1.25;
        margin: 0 0 10px;
    }
    .tutorial-body {
        color: #bdbdbd;
        text-align: center;
        font-size: 13px;
        line-height: 1.6;
        max-width: 500px;
        margin: 0 auto 16px;
    }
    .tutorial-points {
        max-width: 500px;
        margin: 0 auto;
        color: #e5e5e5;
        font-size: 12.5px;
        line-height: 1.85;
    }
    .tutorial-dots {
        display: flex;
        justify-content: center;
        gap: 9px;
        margin: 20px 0 0;
    }
    .tutorial-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        border: 1px solid #777;
        background: #292929;
    }
    .tutorial-dot.active {
        background: #fff;
        border-color: #fff;
        box-shadow: 0 0 0 3px #343434;
    }

    /* The Streamlit controls are anchored to the lower-right of the modal. */
    div[data-testid="stHorizontalBlock"]:has(.st-key-tutorial_previous) {
        position: fixed !important;
        z-index: 10001 !important;
        width: min(345px, 86vw) !important;
        left: 50% !important;
        bottom: max(8vh, calc(50% - 180px)) !important;
        transform: translateX(calc(min(310px, 46vw) - 100%)) !important;
        gap: 7px !important;
    }
    .st-key-tutorial_previous button,
    .st-key-tutorial_next button,
    .st-key-tutorial_skip button {
        min-height: 34px !important;
        height: 34px !important;
        padding: 0 10px !important;
        border-radius: 8px !important;
        font-size: 12px !important;
        font-weight: 500 !important;
        box-shadow: none !important;
    }
    .st-key-tutorial_previous button,
    .st-key-tutorial_next button {
        background: #171717 !important;
        border: 1px solid #444 !important;
        color: #dedede !important;
    }
    .st-key-tutorial_skip button {
        background: #f2f2f2 !important;
        border: 1px solid #f2f2f2 !important;
        color: #111 !important;
    }
    @media (max-width: 600px) {
        .tutorial-card {
            width: 94vw;
            padding: 23px 20px 68px;
            border-radius: 16px;
        }
        div[data-testid="stHorizontalBlock"]:has(.st-key-tutorial_previous) {
            width: min(315px, 88vw) !important;
            bottom: max(6vh, calc(50% - 180px)) !important;
        }
    }
    </style>
    """, unsafe_allow_html=True)

    dots = "".join(
        f'<span class="tutorial-dot {"active" if i == index else ""}"></span>'
        for i in range(total)
    )
    points = "".join(f"<div>•&nbsp;&nbsp;{point}</div>" for point in slide["points"])
    st.markdown(
        f"""
        <div class="tutorial-backdrop">
            <section class="tutorial-card">
                <div class="tutorial-eyebrow">{slide["eyebrow"]}</div>
                <div class="tutorial-icon">{slide["icon"]}</div>
                <div class="tutorial-title">{slide["title"]}</div>
                <div class="tutorial-body">{slide["body"]}</div>
                <div class="tutorial-points">{points}</div>
                <div class="tutorial-dots">{dots}</div>
            </section>
        </div>
        """,
        unsafe_allow_html=True,
    )

    previous_col, next_col, skip_col = st.columns([1, 1, 1])
    with previous_col:
        if st.button("← Previous", key="tutorial_previous", use_container_width=True,
                     disabled=(index == 0)):
            st.session_state["tutorial_slide"] = max(0, index - 1)
            st.rerun()
    with next_col:
        next_label = "Finish ✓" if index == total - 1 else "Next →"
        if st.button(next_label, key="tutorial_next", use_container_width=True):
            if index == total - 1:
                st.session_state["show_tutorial"] = False
                st.session_state["tutorial_completed"] = True
                st.session_state["tutorial_slide"] = 0
            else:
                st.session_state["tutorial_slide"] = index + 1
            st.rerun()
    with skip_col:
        if st.button("Skip", key="tutorial_skip", use_container_width=True):
            st.session_state["show_tutorial"] = False
            st.session_state["tutorial_completed"] = True
            st.session_state["tutorial_slide"] = 0
            st.rerun()


if "show_tutorial" not in st.session_state:
    st.session_state["show_tutorial"] = True
# ---------------------------------------------------------------------------

st.title("FIN-AI")
st.caption("Intelligent Financial Reconciliation Platform")
st.markdown("### Select a reconciliation module")
st.caption("Choose a workflow to load its dedicated inputs, accounting logic and results.")

with st.sidebar:
    if st.button("ⓘ  How to use FIN-AI", use_container_width=True, key="replay_tutorial"):
        st.session_state["show_tutorial"] = True
        st.session_state["tutorial_slide"] = 0
        st.rerun()

module = st.radio(
    "Reconciliation module",
    ["Bank", "Vendor", "Customer"],
    horizontal=True,
    format_func=lambda x: {
        "Bank": "🏦  Bank Reconciliation",
        "Vendor": "🏢  Vendor Reconciliation (AP)",
        "Customer": "👥  Customer Reconciliation (AR)"
    }[x],
    key="selected_module"
)
st.divider()

def get_ai_service():
    """Create an optional Gemini client. Reconciliation remains usable without it."""
    import os
    api_key = os.getenv("GEMINI_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
    model = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
    try:
        api_key = st.secrets.get("GEMINI_API_KEY", api_key) or st.secrets.get("GOOGLE_API_KEY", api_key) or api_key
        model = st.secrets.get("GEMINI_MODEL", model) or model
    except Exception:
        # A local secrets.toml is optional; environment variables also work.
        pass
    return AIService(api_key=api_key, model=model)


def render_ai_insights(module_name, result, issues, source_frames, report_bytes):
    """Optional AI analysis panel; never changes deterministic reconciliation output."""
    st.divider()
    with st.expander("✦ FIN-AI Intelligence | AI-assisted analysis", expanded=False):
        st.caption("AI insights are advisory. Existing reconciliation statuses and accounting outputs are not changed.")
        frames = [f for f in source_frames if isinstance(f, pd.DataFrame)]
        anomaly_key = f"{module_name}_anomalies"
        if anomaly_key not in st.session_state:
            st.session_state[anomaly_key] = detect_anomalies(module_name, result, frames)
        anomalies = st.session_state[anomaly_key]
        service_ready = get_ai_service().available
        if not service_ready:
            st.info("Statistical anomaly screening is available. Add GEMINI_API_KEY to Streamlit secrets to enable Gemini explanations, column mapping and Ask FIN-AI.")
        ai_consent = st.checkbox(
            "I confirm that this reconciliation data is synthetic, anonymised, or approved for processing by Google Gemini.",
            key=f"{module_name}_gemini_consent",
            disabled=not service_ready,
        )
        ai_enabled = service_ready and ai_consent
        if service_ready and not ai_consent:
            st.caption("Gemini requests stay disabled until you explicitly confirm that the data may be shared with the API.")
        if ai_enabled and st.button("Test Gemini connection", key=f"{module_name}_gemini_test"):
            try:
                with st.spinner("Checking Gemini API connection..."):
                    check = get_ai_service().answer(
                        "Reply with the single word OK.", {"connection_check": "FIN-AI"}
                    )
                if check.strip().upper().startswith("OK"):
                    st.success("Gemini connection successful.")
                else:
                    st.success("Gemini responded. Connection is active.")
            except (AIConfigurationError, AIServiceError) as exc:
                st.error(str(exc))
        c1, c2 = st.columns(2)
        c1.metric("Potential anomalies", len(anomalies))
        c2.metric("Exceptions available for analysis", _exception_count(module_name, result))
        if anomalies:
            st.markdown("**Statistical anomaly signals**")
            st.dataframe(pd.DataFrame(anomalies), hide_index=True, use_container_width=True)
        else:
            st.info("No anomaly signals were identified by the current screening rules. This does not guarantee that the data contains no errors.")

        if st.button("Generate AI exception analysis", key=f"{module_name}_ai_analyse", disabled=not ai_enabled):
            try:
                service = get_ai_service()
                with st.spinner("Analysing reconciliation exceptions..."):
                    analysis = analyse_exceptions(service, module_name, result, issues, anomalies)
                st.session_state[f"{module_name}_ai_analysis"] = analysis
            except (AIConfigurationError, AIServiceError) as exc:
                st.warning(str(exc))
        analysis = st.session_state.get(f"{module_name}_ai_analysis")
        if analysis:
            st.markdown("**AI exception analysis**")
            st.markdown(analysis.get("summary", "No summary returned."))
            for item in analysis.get("observations", []):
                with st.container(border=True):
                    st.markdown(f"**{item.get('reference', 'Exception')}** · {item.get('priority', 'Review')}")
                    st.write(item.get("explanation", ""))
                    if item.get("suggested_action"):
                        st.caption("Suggested investigation: " + item["suggested_action"])
            st.caption("AI-generated and advisory. Verify against original source documents.")

        st.markdown("**Ask FIN-AI**")
        question = st.text_input("Ask a question about this reconciliation", key=f"{module_name}_ai_question", placeholder="e.g. Summarise the main reasons for unmatched transactions")
        if st.button("Ask", key=f"{module_name}_ai_ask", disabled=(not bool(question.strip()) or not ai_enabled)):
            try:
                service = get_ai_service()
                with st.spinner("Preparing an answer from the current reconciliation..."):
                    answer = answer_reconciliation_question(service, module_name, result, issues, anomalies, question)
                st.session_state[f"{module_name}_ai_answer"] = answer
            except (AIConfigurationError, AIServiceError) as exc:
                st.warning(str(exc))
        if st.session_state.get(f"{module_name}_ai_answer"):
            st.markdown(st.session_state[f"{module_name}_ai_answer"])

        if st.button("Suggest source-column mappings", key=f"{module_name}_ai_map", disabled=not ai_enabled):
            try:
                service = get_ai_service()
                mapping_frames = source_frames[:2]
                suggestions = []
                for idx, frame in enumerate(mapping_frames):
                    suggestions.append(suggest_column_mappings(service, list(frame.columns), module_name, "Statement" if idx == 0 else "Company Ledger"))
                st.session_state[f"{module_name}_ai_mapping"] = suggestions
            except (AIConfigurationError, AIServiceError) as exc:
                st.warning(str(exc))
        for mapping in st.session_state.get(f"{module_name}_ai_mapping", []):
            st.dataframe(pd.DataFrame(mapping), hide_index=True, use_container_width=True)

        if analysis:
            try:
                updated_report = append_ai_insights(report_bytes, module_name, analysis, anomalies)
                st.download_button("Download report with AI Insights", updated_report,
                    f"FIN_AI_{module_name}_Reconciliation_with_AI_Insights.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"{module_name}_ai_report")
            except Exception as exc:
                st.warning(f"Could not append AI insights to the report: {exc}")


def _exception_count(module_name, result):
    if module_name == "Bank":
        return len(result.get("manual_review", [])) + len(result.get("bank_only", [])) + len(result.get("gl_only", []))
    return len(result.get("review", [])) + len(result.get("statement_only", [])) + len(result.get("ledger_only", []))


def render_bank():
    st.header("Bank Reconciliation")
    st.caption("Bank Statement PDF vs Company General Ledger")
    with st.expander("⚙️ Inputs & reconciliation settings", expanded=True):
        st.subheader("Bank inputs")
        sample = st.checkbox("Use embedded sample data", value=True, key="bank_sample")
        bank_upload = st.file_uploader("Bank Statement (PDF)", type=["pdf"], disabled=sample, key="bank_pdf")
        gl_upload = st.file_uploader("Company General Ledger (Excel)", type=["xlsx", "xls"], disabled=sample, key="bank_gl")
        st.caption("Sample dataset: 90 bank transactions and 90 GL entries.")
        amount_tol = st.number_input("Amount tolerance (₹)", 0.0, 100.0, 1.0, 0.25, key="bank_tol")
        date_tol = st.number_input("Date tolerance (days)", 0, 7, 2, key="bank_days")
        fuzzy = st.slider("Description similarity (%)", 50, 100, 85, key="bank_fuzzy")
        margin = st.slider("Minimum candidate score gap", 0, 30, 5, key="bank_margin")
        run = st.button("Run Bank reconciliation", type="primary", use_container_width=True)

    if run:
        try:
            if sample:
                bank_source = SAMPLE_DIR / "sample_bank_statement.pdf"
                gl_source = SAMPLE_DIR / "sample_company_general_ledger.xlsx"
            else:
                if not bank_upload or not gl_upload:
                    st.error("Upload both the Bank Statement PDF and General Ledger workbook.")
                    return
                bank_source, gl_source = bank_upload, gl_upload
            with st.spinner("Reconciling bank transactions..."):
                bank_raw, bank_meta = extract_bank_pdf(bank_source)
                gl_raw, gl_meta = extract_gl_excel(gl_source)
                issues = validate_bank(bank_raw, bank_meta) + validate_gl(gl_raw)
                result = reconcile(clean_bank(bank_raw), clean_gl(gl_raw), amount_tol, fuzzy, date_tol, margin)
                report = build_report(result, issues, bank_meta, gl_meta, bank_raw=bank_raw, gl_raw=gl_raw)
            st.session_state["bank_result"] = (result, issues, bank_meta, gl_meta, report, bank_raw, gl_raw)
            st.success("Bank reconciliation completed.")
        except Exception as exc:
            st.error(f"Bank reconciliation failed: {exc}")

    saved = st.session_state.get("bank_result")
    if saved:
        if len(saved) >= 7:
            result, issues, bank_meta, gl_meta, report, bank_raw_saved, gl_raw_saved = saved
        else:
            result, issues, bank_meta, gl_meta, report = saved
            bank_raw_saved, gl_raw_saved = pd.DataFrame(), pd.DataFrame()
        matched = pd.DataFrame(result["matched"])
        cols = st.columns(5)
        metrics = [
            len(matched[matched["Matching Stage"] == "Stage 1"]) if not matched.empty else 0,
            len(matched[matched["Matching Stage"] == "Stage 2"]) if not matched.empty else 0,
            len(result["manual_review"]), len(result["bank_only"]), len(result["gl_only"])
        ]
        for col, label, value in zip(cols, ["Direct Matches", "Description-Assisted Matches", "Requires Your Review", "Bank Transactions Not in General Ledger", "General Ledger Transactions Not in Bank Statement"], metrics):
            col.metric(label, value)
        if not matched.empty:
            st.subheader("Matched transactions")
            st.dataframe(matched, hide_index=True, use_container_width=True)
        if result["manual_review"]:
            st.subheader("Requires Your Review")
            st.dataframe(pd.DataFrame(result["manual_review"]).drop(columns=["Candidate GL Rows"], errors="ignore"), hide_index=True, use_container_width=True)
        with st.expander("Unmatched transactions"):
            st.write("Bank Transactions Not in General Ledger")
            st.dataframe(result["bank_only"], hide_index=True, use_container_width=True)
            st.write("General Ledger Transactions Not in Bank Statement")
            st.dataframe(result["gl_only"], hide_index=True, use_container_width=True)
        if issues:
            st.warning(f"{len(issues)} validation observation(s)")
            st.dataframe(pd.DataFrame(issues), hide_index=True, use_container_width=True)
        st.download_button("Download Bank Excel report", report, "FIN_AI_Bank_Reconciliation_Report.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        render_ai_insights("Bank", result, issues, [bank_raw_saved, gl_raw_saved], report)
    else:
        st.info("Choose embedded sample data or upload your own files, then run the reconciliation.")

def render_ap_ar(module_name):
    is_vendor = module_name == "Vendor"
    label = "Vendor" if is_vendor else "Customer"
    left_title = f"{label} Statement"
    right_title = "Company AP Ledger" if is_vendor else "Company AR Ledger"
    st.header(f"{label} Reconciliation")
    st.caption(f"{left_title} vs {right_title}")
    st.markdown('<p class="module-note">Structured Excel/CSV import is supported. The AP/AR PDF and OCR import is not enabled in this demo version.</p>', unsafe_allow_html=True)

    with st.expander("⚙️ Inputs & reconciliation settings", expanded=True):
        st.subheader(f"{label} inputs")
        sample = st.checkbox("Use embedded sample data", value=True, key=f"{module_name}_sample")
        left_upload = st.file_uploader(f"{left_title} (Excel/CSV)", type=["xlsx", "xls", "csv"], disabled=sample, key=f"{module_name}_left")
        right_upload = st.file_uploader(f"{right_title} (Excel/CSV)", type=["xlsx", "xls", "csv"], disabled=sample, key=f"{module_name}_right")
        default_sign = 1  # Embedded Vendor and Customer samples use Credit - Debit
        left_sign = st.selectbox(f"{left_title} sign mapping", list(SIGN_OPTIONS), index=default_sign, key=f"{module_name}_left_sign")
        right_sign = st.selectbox(f"{right_title} sign mapping", list(SIGN_OPTIONS), index=default_sign, key=f"{module_name}_right_sign")
        amount_tol = st.number_input("Document amount tolerance", min_value=0.0, max_value=1000.0, value=0.01, step=0.01, key=f"{module_name}_tol")
        left_sheet = st.text_input("Statement worksheet (optional)", key=f"{module_name}_left_sheet", disabled=sample)
        right_sheet = st.text_input("Ledger worksheet (optional)", key=f"{module_name}_right_sheet", disabled=sample)
        run = st.button(f"Run {label} reconciliation", type="primary", use_container_width=True)

    if run:
        try:
            if sample:
                left_path = SAMPLE_DIR / ("sample_vendor_statement.xlsx" if is_vendor else "sample_customer_statement.xlsx")
                right_path = SAMPLE_DIR / ("sample_company_ap_ledger.xlsx" if is_vendor else "sample_company_ar_ledger.xlsx")
                left_raw, _ = load_table(left_path)
                right_raw, _ = load_table(right_path)
            else:
                if not left_upload or not right_upload:
                    st.error(f"Upload both the {left_title} and {right_title}.")
                    return
                left_raw, _ = load_table(left_upload, left_sheet or None)
                right_raw, _ = load_table(right_upload, right_sheet or None)

            left_norm = normalise_entries(left_raw, module_name, left_title, SIGN_OPTIONS[left_sign])
            right_norm = normalise_entries(right_raw, module_name, right_title, SIGN_OPTIONS[right_sign])
            issues = validate_entries(left_norm, left_title) + validate_entries(right_norm, right_title)

            if is_vendor:
                result = reconcile_vendor(left_raw, right_raw, SIGN_OPTIONS[left_sign], SIGN_OPTIONS[right_sign], amount_tol)
            else:
                result = reconcile_customer(left_raw, right_raw, SIGN_OPTIONS[left_sign], SIGN_OPTIONS[right_sign], amount_tol)

            combined = pd.concat([result["statement"], result["ledger"]], ignore_index=True)
            suggestions = propose_reference_allocations(combined, module_name)
            st.session_state[f"{module_name}_result"] = (result, issues, suggestions, left_raw, right_raw)
            st.session_state.pop(f"{module_name}_confirmed_allocations", None)
            st.success(f"{label} reconciliation completed.")
        except Exception as exc:
            st.error(f"{label} reconciliation failed: {exc}")

    saved = st.session_state.get(f"{module_name}_result")
    if not saved:
        st.info("Choose embedded sample data or upload your own files, then run the reconciliation.")
        return

    if len(saved) == 5:
        result, issues, suggestions, left_raw, right_raw = saved
    else:  # Backward compatibility with a session created before the report update.
        result, issues, suggestions = saved
        left_raw, right_raw = result["statement"], result["ledger"]
    st.subheader("Reconciliation overview")
    cols = st.columns(5)
    metrics = [
        len(result["statement"]), len(result["ledger"]), len(result["matched"]),
        len(result["review"]), len(result["statement_only"]) + len(result["ledger_only"])
    ]
    for col, title, value in zip(cols, ["Statement Transactions", "Company Ledger Transactions", "Direct Matches", "Requires Your Review", "Not Matched"], metrics):
        col.metric(title, value)

    st.caption("Exact document matching uses counterparty, document type, normalised document number, currency and amount. Similarity-based candidates are review-only.")
    st.subheader("Matched Transactions")
    if result["matched"].empty:
        st.info("No exact document matches were identified.")
    else:
        st.dataframe(result["matched"], hide_index=True, use_container_width=True)
        st.caption("Match explanations are included in the 'Match Basis' column.")

    if not result["review"].empty:
        st.subheader("Requires Your Review")
        st.dataframe(result["review"], hide_index=True, use_container_width=True)

    with st.expander("Not Matched Transactions"):
        st.write(f"{label} Transactions Not in Company Ledger")
        st.dataframe(result["statement_only"], hide_index=True, use_container_width=True)
        st.write("Company Ledger Transactions Not in Statement")
        st.dataframe(result["ledger_only"], hide_index=True, use_container_width=True)

    st.subheader("Payment / receipt allocation suggestions")
    st.caption("Only explicit invoice references in settlement references generate suggestions. Confirmations are review outputs only; no accounting entry is posted.")
    confirmed_allocations = pd.DataFrame()
    if suggestions.empty:
        st.info("No explicit-reference allocation suggestions found. No FIFO or amount-only allocation is assumed.")
    else:
        edited = st.data_editor(suggestions.assign(Confirm=False), hide_index=True, use_container_width=True,
                                disabled=[c for c in suggestions.columns if c != "Suggested Amount"])
        confirmed = edited[edited["Confirm"] == True].copy()
        if not confirmed.empty:
            confirmed = confirmed.rename(columns={"Suggested Amount": "Allocated Amount"})
            alloc_issues = validate_allocations(confirmed, pd.concat([result["statement"], result["ledger"]], ignore_index=True))
            if alloc_issues:
                st.error("Allocation control failed: " + "; ".join(alloc_issues))
            else:
                confirmed_allocations = confirmed
                st.session_state[f"{module_name}_confirmed_allocations"] = confirmed
                st.success(f"{len(confirmed)} allocation(s) confirmed for this session.")

    if issues:
        st.warning(f"{len(issues)} validation observation(s)")
        st.dataframe(pd.DataFrame(issues), hide_index=True, use_container_width=True)

    confirmed_allocations = st.session_state.get(f"{module_name}_confirmed_allocations", confirmed_allocations)
    report = build_ap_ar_report(
        result, module_name, issues, confirmed_allocations,
        suggestions=suggestions, statement_raw=left_raw, ledger_raw=right_raw
    )
    st.download_button(f"Download {label} Excel working paper", report, f"FIN_AI_{module_name}_Reconciliation_Report.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    render_ai_insights(module_name, result, issues, [left_raw, right_raw], report)
    st.caption("Demo controls: source traceability is retained; user confirmation is required for allocations; no ERP posting or persistent audit database is included.")

if module == "Bank":
    render_bank()
elif module == "Vendor":
    render_ap_ar("Vendor")
else:
    render_ap_ar("Customer")

st.sidebar.divider()
st.sidebar.caption("FIN-AI • Bank / AP / AR • Human review for uncertain cases • No ERP posting")


# Show the onboarding modal above the fully rendered FIN-AI interface.
if st.session_state.get("show_tutorial", False):
    render_tutorial()
