"""Summarise reconciliation exceptions without modifying matching outcomes."""
from ai_prompts import SYSTEM_GUARDRAILS, EXCEPTION_ANALYSIS_PROMPT
from ai_schemas import EXCEPTION_ANALYSIS_SCHEMA
from ai_utils import compact_result

def analyse_exceptions(service, module_name, result, issues, anomalies):
    payload={"module":module_name,"reconciliation":compact_result(module_name,result),
             "validation_observations":(issues or [])[:100],"statistical_anomaly_signals":(anomalies or [])[:100]}
    return service.generate_json(SYSTEM_GUARDRAILS+"\n"+EXCEPTION_ANALYSIS_PROMPT,
                                 payload,"finai_exception_analysis",EXCEPTION_ANALYSIS_SCHEMA)
