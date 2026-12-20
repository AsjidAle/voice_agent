"""Remove internal response diagnostics from customer-facing API payloads."""

_DIAGNOSTICS = {"path", "paths", "layer", "decision", "answer_id", "sources"}


def conversation_view(value, diagnostics=False):
    if diagnostics:
        return value
    if isinstance(value, list):
        return [conversation_view(item) for item in value]
    if isinstance(value, dict):
        return {key: conversation_view(item) for key, item in value.items() if key not in _DIAGNOSTICS}
    return value
