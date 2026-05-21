"""
AI Analysis Service — domain-specific prompt engineering for FL decoding.

Consumes llm_service.complete() with carefully crafted prompts
for each analysis task.
"""

import json
import logging
from typing import Any, Optional

from app.services.llm_service import llm_service, AIRole

logger = logging.getLogger("stonebreaker.ai")


def _build_dictionary_context(dictionary_entries: list[dict]) -> str:
    """Format known dictionary entries as context for prompts."""
    if not dictionary_entries:
        return "No known mappings yet."
    lines = []
    for e in dictionary_entries[:100]:  # Cap to avoid token bloat
        conf = f"{e.get('confidence', 0):.0%}"
        lines.append(f"  {e['conlang']} = {e['english']} ({conf})")
    return "Known dictionary mappings:\n" + "\n".join(lines)


def _parse_json_response(content: str) -> Optional[dict | list]:
    """Try to extract JSON from an LLM response (handles markdown fences)."""
    text = content.strip()
    # Strip markdown code fences
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last fence lines
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object/array in the response
        for start, end in [("{", "}"), ("[", "]")]:
            idx_start = text.find(start)
            idx_end = text.rfind(end)
            if idx_start != -1 and idx_end > idx_start:
                try:
                    return json.loads(text[idx_start:idx_end + 1])
                except json.JSONDecodeError:
                    continue
        return None


async def suggest_token_mapping(
    token: str,
    variant: str,
    contexts: list[dict],
    existing_dictionary: list[dict],
) -> Optional[dict[str, Any]]:
    """
    Suggest an English mapping for a single conlang token.

    Returns {english, confidence, reasoning, alternatives, pos_guess, model_used}
    or None if AI is unavailable.
    """
    if not llm_service.is_role_available(AIRole.translation):
        return None

    dict_context = _build_dictionary_context(existing_dictionary)

    # Format occurrence contexts
    context_lines = []
    for ctx in contexts[:10]:
        before = ctx.get("context_before", "")
        raw = ctx.get("token_raw", token)
        after = ctx.get("context_after", "")
        context_lines.append(f"  ...{before} [{raw}] {after}...")

    contexts_text = "\n".join(context_lines) if context_lines else "  No context examples available."

    messages = [
        {
            "role": "system",
            "content": (
                "You are a linguistic analyst specializing in decoding constructed languages (conlangs) "
                "from the Forgotten Languages blog. These are synthetic languages with real grammatical "
                "structure. Your task is to suggest English translations for unknown tokens based on "
                "contextual usage patterns and known mappings.\n\n"
                "Respond ONLY with a JSON object (no markdown, no explanation outside JSON)."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Variant: {variant}\n"
                f"Target token: \"{token}\"\n\n"
                f"{dict_context}\n\n"
                f"Occurrences in context:\n{contexts_text}\n\n"
                "Based on the positional patterns, surrounding known words, and grammatical behavior, "
                "suggest what this token most likely means in English.\n\n"
                "Respond with JSON:\n"
                "{\n"
                '  "english": "suggested translation",\n'
                '  "confidence": 0.0-1.0,\n'
                '  "reasoning": "brief explanation of why",\n'
                '  "alternatives": ["alt1", "alt2"],\n'
                '  "pos_guess": "noun|verb|adj|adv|prep|conj|det|pron|other"\n'
                "}"
            ),
        },
    ]

    result = await llm_service.complete(AIRole.translation, messages)
    if not result:
        return None

    parsed = _parse_json_response(result["content"])
    if not parsed or not isinstance(parsed, dict):
        # Return raw content as reasoning with low confidence
        return {
            "english": "",
            "confidence": 0.0,
            "reasoning": result["content"][:500],
            "alternatives": [],
            "pos_guess": "other",
            "model_used": result["model_used"],
        }

    parsed["model_used"] = result["model_used"]
    return parsed


async def approximate_section(
    section_text: str,
    variant: str,
    known_mappings: dict[str, str],
    surrounding_english: str = "",
) -> Optional[dict[str, Any]]:
    """
    Generate an English approximation of a conlang section.

    Returns {approximation, confidence, notes, model_used} or None.
    """
    if not llm_service.is_role_available(AIRole.approximation):
        return None

    # Build inline glossary
    gloss_lines = [f"  {k} = {v}" for k, v in list(known_mappings.items())[:80]]
    gloss_text = "\n".join(gloss_lines) if gloss_lines else "  (none)"

    messages = [
        {
            "role": "system",
            "content": (
                "You are a linguistic analyst decoding constructed languages from the Forgotten Languages blog. "
                "Given a passage in a conlang variant, known word mappings, and surrounding English context, "
                "produce a best-effort English approximation of the passage. Mark uncertain sections with [?]. "
                "This is an approximation, not a precise translation.\n\n"
                "Respond ONLY with a JSON object."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Variant: {variant}\n\n"
                f"Known mappings:\n{gloss_text}\n\n"
                + (f"Surrounding English context:\n  {surrounding_english}\n\n" if surrounding_english else "")
                + f"Conlang passage to approximate:\n  {section_text}\n\n"
                "Respond with JSON:\n"
                "{\n"
                '  "approximation": "English approximation of the passage",\n'
                '  "confidence": 0.0-1.0,\n'
                '  "notes": "brief notes on certainty and assumptions"\n'
                "}"
            ),
        },
    ]

    result = await llm_service.complete(AIRole.approximation, messages, max_tokens=4096)
    if not result:
        return None

    parsed = _parse_json_response(result["content"])
    if not parsed or not isinstance(parsed, dict):
        return {
            "approximation": result["content"][:2000],
            "confidence": 0.2,
            "notes": "Raw model output (JSON parse failed)",
            "model_used": result["model_used"],
        }

    parsed["model_used"] = result["model_used"]
    return parsed


async def batch_classify_tokens(
    tokens_with_contexts: list[dict],
    variant: str,
    existing_dictionary: list[dict],
) -> Optional[list[dict]]:
    """
    Classify a batch of tokens in one LLM call.

    tokens_with_contexts: [{token, contexts: [{context_before, context_after}]}]

    Returns list of {token, english, confidence, pos_guess} or None.
    """
    if not llm_service.is_role_available(AIRole.token_classify):
        return None

    dict_context = _build_dictionary_context(existing_dictionary)

    # Format tokens
    token_descriptions = []
    for item in tokens_with_contexts[:20]:  # Limit batch size
        tok = item["token"]
        ctxs = item.get("contexts", [])[:3]
        ctx_strs = []
        for c in ctxs:
            ctx_strs.append(f"    ...{c.get('context_before', '')} [{tok}] {c.get('context_after', '')}...")
        ctx_text = "\n".join(ctx_strs) if ctx_strs else "    (no context)"
        token_descriptions.append(f"  Token: \"{tok}\"\n{ctx_text}")

    tokens_text = "\n\n".join(token_descriptions)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a linguistic analyst classifying tokens from a constructed language. "
                "For each token, suggest an English meaning and part-of-speech classification "
                "based on usage patterns.\n\n"
                "Respond ONLY with a JSON array."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Variant: {variant}\n\n"
                f"{dict_context}\n\n"
                f"Tokens to classify:\n\n{tokens_text}\n\n"
                "Respond with a JSON array:\n"
                "[\n"
                '  {"token": "...", "english": "...", "confidence": 0.0-1.0, "pos_guess": "noun|verb|..."},\n'
                "  ...\n"
                "]"
            ),
        },
    ]

    result = await llm_service.complete(AIRole.token_classify, messages, max_tokens=4096)
    if not result:
        return None

    parsed = _parse_json_response(result["content"])
    if not parsed or not isinstance(parsed, list):
        return None

    # Attach model info
    for item in parsed:
        item["model_used"] = result["model_used"]
    return parsed


async def detect_patterns(
    sections_text: list[str],
    variant: str,
    dictionary: list[dict],
) -> Optional[dict[str, Any]]:
    """
    Detect grammatical and structural patterns across sections.

    Returns {patterns: [{pattern, description, examples, confidence}], model_used} or None.
    """
    if not llm_service.is_role_available(AIRole.pattern_analysis):
        return None

    dict_context = _build_dictionary_context(dictionary)

    # Join sections with separators
    sections_joined = "\n---\n".join(s[:500] for s in sections_text[:10])

    messages = [
        {
            "role": "system",
            "content": (
                "You are a computational linguist analyzing constructed languages. "
                "Examine these text sections and identify recurring grammatical patterns, "
                "morphological rules, word-order tendencies, and structural regularities.\n\n"
                "Respond ONLY with a JSON object."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Variant: {variant}\n\n"
                f"{dict_context}\n\n"
                f"Text sections:\n{sections_joined}\n\n"
                "Identify patterns. Respond with JSON:\n"
                "{\n"
                '  "patterns": [\n'
                "    {\n"
                '      "pattern": "short label",\n'
                '      "description": "what this pattern means",\n'
                '      "examples": ["example1", "example2"],\n'
                '      "confidence": 0.0-1.0\n'
                "    }\n"
                "  ]\n"
                "}"
            ),
        },
    ]

    result = await llm_service.complete(AIRole.pattern_analysis, messages, max_tokens=4096)
    if not result:
        return None

    parsed = _parse_json_response(result["content"])
    if not parsed or not isinstance(parsed, dict):
        return None

    parsed["model_used"] = result["model_used"]
    return parsed
