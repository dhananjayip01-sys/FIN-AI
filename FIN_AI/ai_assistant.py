"""Conversational Q&A grounded in the currently selected reconciliation."""
from ai_prompts import SYSTEM_GUARDRAILS, ASSISTANT_PROMPT
from ai_utils import compact_result

def answer_reconciliation_question(service,module_name,result,issues,anomalies,question):
    payload={"module":module_name,"question":str(question)[:1500],
             "reconciliation":compact_result(module_name,result),
             "validation_observations":(issues or [])[:80],
             "anomaly_signals":(anomalies or [])[:80]}
    return service.answer(SYSTEM_GUARDRAILS+"\n"+ASSISTANT_PROMPT,payload)
