"""Validated response contracts for optional FIN-AI language-model features."""
from __future__ import annotations

EXCEPTION_ANALYSIS_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "observations": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "reference": {"type": "string"},
                "priority": {"type": "string", "enum": ["High", "Medium", "Low", "Review"]},
                "explanation": {"type": "string"},
                "suggested_action": {"type": "string"},
                "evidence": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["reference", "priority", "explanation", "suggested_action", "evidence"],
        }},
    }, "required": ["summary", "observations"],
}

MAPPING_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {"mappings": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "properties": {
            "source_column": {"type": "string"},
            "suggested_field": {"type": "string"},
            "confidence": {"type": "string", "enum": ["High", "Medium", "Low"]},
            "reason": {"type": "string"},
        }, "required": ["source_column", "suggested_field", "confidence", "reason"],
    }}}, "required": ["mappings"],
}
