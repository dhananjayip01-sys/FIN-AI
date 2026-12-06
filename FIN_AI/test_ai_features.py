"""Offline tests for optional Gemini AI features. No API key or network is required."""
from io import BytesIO
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import sys
import pandas as pd
from openpyxl import Workbook, load_workbook
from ai_service import AIService, AIConfigurationError
from ai_utils import compact_result
from anomaly_detector import detect_anomalies
from ai_report import append_ai_insights


def install_fake_gemini(response_text):
    google = ModuleType("google")
    genai = ModuleType("google.genai")
    types = ModuleType("google.genai.types")

    class FakeConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeHttpOptions:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeModels:
        def generate_content(self, **kwargs):
            self.last_request = kwargs
            return SimpleNamespace(text=response_text)

    class FakeClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.models = FakeModels()

    genai.Client = FakeClient
    genai.types = types
    types.GenerateContentConfig = FakeConfig
    types.HttpOptions = FakeHttpOptions
    google.genai = genai
    return {"google": google, "google.genai": genai, "google.genai.types": types}


def main():
    # Missing credentials must fail gracefully before any network call.
    try:
        AIService().answer("system", {"question": "test"})
    except AIConfigurationError:
        pass
    else:
        raise AssertionError("Gemini service should request configuration when no key is present")

    # Verify text and JSON generation through a mocked SDK (no external API call).
    fake_modules = install_fake_gemini('{"summary":"Review one item.","observations":[]}')
    with patch.dict(sys.modules, fake_modules):
        service = AIService(api_key="unit-test-key")
        parsed = service.generate_json("system", {"test": True}, "test_schema", {
            "type": "object", "properties": {"summary": {"type": "string"}},
            "required": ["summary"],
        })
        assert parsed["summary"] == "Review one item."

    fake_modules = install_fake_gemini("OK")
    with patch.dict(sys.modules, fake_modules):
        service = AIService(api_key="unit-test-key")
        assert service.answer("system", {"connection_check": "FIN-AI"}) == "OK"

    # Clear synthetic outlier should be identified without an LLM.
    bank = pd.DataFrame({"Source Row": [2, 3, 4, 5, 6, 7], "Deposit": [100, 101, 99, 102, 98, 10000]})
    signals = detect_anomalies("Bank", {"bank_data": bank}, [])
    assert any(x["Amount"] == 10000 for x in signals), signals

    # Common sensitive identifier columns are masked before AI context is sent.
    result = {"bank_only": [{"Source Row": 4, "Amount": 125, "Account Number": "123456789"}]}
    context = compact_result("Bank", result)
    assert context["bank_only"][0]["Account Number"] == "[REDACTED]"

    # AI Insights sheet is appended without replacing the existing report sheet.
    buffer = BytesIO()
    wb = Workbook()
    wb.active.title = "Summary"
    wb.save(buffer)
    analysis = {"summary": "One exception should be checked.", "observations": [{
        "reference": "BANK-ROW-4", "priority": "Medium", "explanation": "The description differs.",
        "suggested_action": "Inspect the payment reference.", "evidence": ["Bank source row 4"]
    }]}
    output = append_ai_insights(buffer.getvalue(), "Bank", analysis, signals)
    result_wb = load_workbook(BytesIO(output))
    assert "Summary" in result_wb.sheetnames and "AI Insights" in result_wb.sheetnames
    assert result_wb["AI Insights"]["B4"].value == "One exception should be checked."

    print("PASS: Gemini adapter configuration, mocked text/JSON requests, offline anomaly screening, redaction and report append.")


if __name__ == "__main__":
    main()
