"""AI-assisted column mapping; suggestions never modify source data."""
from ai_prompts import SYSTEM_GUARDRAILS, MAPPING_PROMPT
from ai_schemas import MAPPING_SCHEMA

CANONICAL_FIELDS = [
    "Counterparty", "Counterparty Code", "Document Date", "Posting Date", "Due Date",
    "Document Number", "Document Type", "Description", "Reference", "Settlement Reference",
    "Debit", "Credit", "Amount", "Currency", "Transaction Date", "Withdrawal", "Deposit", "Balance",
]

def suggest_column_mappings(service, columns, module_name, source_type):
    if not columns:
        return []
    result = service.generate_json(
        SYSTEM_GUARDRAILS + "\n" + MAPPING_PROMPT,
        {"module": module_name, "source_type": source_type,
         "source_columns": [str(c) for c in columns], "allowed_canonical_fields": CANONICAL_FIELDS},
        "finai_column_mappings", MAPPING_SCHEMA,
    )
    allowed = set(CANONICAL_FIELDS) | {"Unmapped"}
    source_allowed = {str(c) for c in columns}
    clean = []
    for item in result.get("mappings", []):
        if item.get("source_column") in source_allowed and item.get("suggested_field") in allowed:
            clean.append(item)
    return clean
