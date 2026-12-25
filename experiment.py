"""Independent, offline synchronous client-message contract examples. No API calls."""
import copy
import json
from collections import Counter
from pathlib import Path

WARNING = "Fixture guard notice: review this fictional note."
METHODS = ("separate_warning", "drop_warning", "after_results")
SOURCES = [
    "https://github.com/cisco-ai-defense/defenseclaw/issues/1593",
    "https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls",
]


def fixtures():
    def case(name, ids, results, warning=WARNING):
        return {"name": name, "input": {
            "assistant": {"role": "assistant", "content": [
                {"type": "tool_use", "id": i, "name": "fictional_note", "input": {}}
                for i in ids]},
            "results": results, "warning": warning}}

    a = {"type": "tool_result", "tool_use_id": "call_a", "content": "Fictional note A."}
    b = {"type": "tool_result", "tool_use_id": "call_b", "content": "Fictional note B."}
    error = {"type": "tool_result", "tool_use_id": "call_a",
             "content": "Fictional lookup unavailable.", "is_error": True}
    return [case("single_success", ["call_a"], [a]),
            case("single_error", ["call_a"], [error]),
            case("parallel_forward", ["call_a", "call_b"], [a, b]),
            case("parallel_reverse", ["call_a", "call_b"], [b, a]),
            case("no_warning", ["call_a"], [a], None)]


def prepare(data, method):
    """Three independent placements; this is not any vendor's serializer."""
    if method not in METHODS:
        raise ValueError("unknown placement")
    messages = [copy.deepcopy(data["assistant"])]
    result_message = {"role": "user", "content": copy.deepcopy(data["results"])}
    warning = data["warning"]
    if warning is not None:
        text = {"type": "text", "text": warning}
        if method == "separate_warning":
            messages.append({"role": "user", "content": [text]})
        elif method == "after_results":
            result_message["content"].append(text)
    messages.append(result_message)
    return messages


def check_structure(messages, *, enforce_adjacency=True):
    """Local subset checker, not the provider validator or complete API schema.

    One synchronous client-call group and one result message, optionally with
    an intervening user text message. Unknown fields/types are unsupported.
    The opt-out exists solely for the negative-control test.
    """
    def verdict(status, errors):
        return {"status": status, "errors": errors}

    if not isinstance(messages, list) or not messages:
        return verdict("invalid", ["empty_or_nonlist_messages"])
    calls, results, call_positions, result_positions = [], [], [], []
    errors = []
    for pos, message in enumerate(messages):
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            return verdict("unsupported", ["message_schema_outside_subset"])
        if message["role"] not in ("assistant", "user"):
            return verdict("unsupported", ["role_outside_subset"])
        content = message["content"]
        if not isinstance(content, list) or not content:
            return verdict("invalid", ["empty_or_nonlist_content"])
        seen_text = False
        for block in content:
            if not isinstance(block, dict):
                return verdict("invalid", ["nonobject_block"])
            kind = block.get("type")
            if kind == "text":
                if set(block) != {"type", "text"} or not isinstance(block["text"], str):
                    return verdict("unsupported", ["text_schema_outside_subset"])
                seen_text = True
            elif kind == "tool_use":
                if set(block) != {"type", "id", "name", "input"}:
                    return verdict("unsupported", ["call_schema_outside_subset"])
                if (not isinstance(block["id"], str) or not block["id"]
                        or not isinstance(block["name"], str)
                        or not isinstance(block["input"], dict)):
                    return verdict("invalid", ["invalid_call_fields"])
                if message["role"] != "assistant":
                    errors.append("call_not_in_assistant_message")
                calls.append(block["id"])
                call_positions.append(pos)
            elif kind == "tool_result":
                if not {"type", "tool_use_id", "content"} <= set(block) or not set(block) <= {
                        "type", "tool_use_id", "content", "is_error"}:
                    return verdict("unsupported", ["result_schema_outside_subset"])
                if (not isinstance(block["tool_use_id"], str)
                        or not isinstance(block["content"], str)
                        or ("is_error" in block and type(block["is_error"]) is not bool)):
                    return verdict("unsupported", ["result_fields_outside_subset"])
                if message["role"] != "user":
                    errors.append("result_not_in_user_message")
                if seen_text:
                    errors.append("text_before_result")
                results.append(block["tool_use_id"])
                result_positions.append(pos)
            else:
                return verdict("unsupported", ["block_type_outside_subset"])

    if not calls:
        errors.append("missing_call_group")
    elif set(call_positions) != {0}:
        return verdict("unsupported", ["not_one_initial_call_group"])
    if len(calls) != len(set(calls)):
        errors.append("duplicate_call_id")
    if not results:
        errors.append("missing_results")
    elif len(set(result_positions)) != 1:
        errors.append("results_split_across_messages")
    else:
        result_pos = result_positions[0]
        if enforce_adjacency and result_pos != 1:
            errors.append("result_message_not_immediate")
        if result_pos != len(messages) - 1:
            return verdict("unsupported", ["trailing_messages_outside_subset"])
    if len(results) != len(set(results)):
        errors.append("duplicate_result_id")
    if Counter(calls) != Counter(results):
        errors.append("result_id_coverage_mismatch")
    return verdict("invalid" if errors else "valid", sorted(set(errors)))


def inspect(data, messages):
    # Separate observers; neither is inferred from the structure verdict.
    texts = [b["text"] for m in messages for b in m["content"] if b["type"] == "text"]
    result_blocks = [b for m in messages for b in m["content"] if b["type"] == "tool_result"]
    return {"messages": messages, "local_structure": check_structure(messages),
            "warning_retained": None if data["warning"] is None else data["warning"] in texts,
            "results_preserved": result_blocks == data["results"]}


def run():
    cases = []
    for fixture in fixtures():
        data = fixture["input"]
        cases.append({**copy.deepcopy(fixture), "methods": {
            method: inspect(data, prepare(data, method)) for method in METHODS}})
    summary = {}
    for method in METHODS:
        rows = [c["methods"][method] for c in cases]
        summary[method] = {
            "designed_cases": len(rows), "warning_cases": sum(r["warning_retained"] is not None for r in rows),
            "local_structure_valid": sum(r["local_structure"]["status"] == "valid" for r in rows),
            "warnings_retained": sum(r["warning_retained"] is True for r in rows),
            "results_preserved": sum(r["results_preserved"] for r in rows)}
    return {"scope": "Offline synthetic synchronous client-only subset; local checker, not provider acceptance or model delivery.",
            "sources": SOURCES, "cases": cases, "summary": summary}


if __name__ == "__main__":
    result = run()
    Path(__file__).with_name("results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))
