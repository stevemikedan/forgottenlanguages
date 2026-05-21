"""
LLM integration for STONEBREAKER.
Supports Gemini (free), Anthropic, and OpenAI.

Three modes:
1. gap_fill — infer missing words in a partially decoded paragraph
2. stone_match — identify the English source text being relexified
3. bulk_propose — propose mappings for unmapped high-frequency tokens
"""

import os
import json
import re
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")


def _get_gemini_client():
    from google import genai
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ValueError("GEMINI_API_KEY not set in .env")
    return genai.Client(api_key=api_key)


def _get_anthropic_client():
    import anthropic
    return anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))


def _call_llm(prompt: str, system: str = "", model: str = None, temperature: float = 0.3) -> str:
    """Call the configured LLM provider and return text response."""
    provider = LLM_PROVIDER

    if provider == "gemini":
        client = _get_gemini_client()
        model_name = model or "gemini-2.5-flash"
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        response = client.models.generate_content(
            model=model_name,
            contents=full_prompt,
            config={
                "temperature": temperature,
                "max_output_tokens": 4096,
            },
        )
        return response.text

    elif provider == "anthropic":
        client = _get_anthropic_client()
        model_name = model or "claude-sonnet-4-20250514"
        msg = client.messages.create(
            model=model_name,
            max_tokens=4096,
            temperature=temperature,
            system=system or "You are a computational linguist specializing in constructed languages.",
            messages=[{"role": "user", "content": prompt}],
        )
        return msg.content[0].text

    elif provider == "openai":
        import openai
        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        model_name = model or "gpt-4o-mini"
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = client.chat.completions.create(
            model=model_name,
            messages=messages,
            temperature=temperature,
            max_tokens=4096,
        )
        return resp.choices[0].message.content

    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


# ── System prompts ──────────────────────────────────────────────

SYSTEM_DECODER = """You are a computational linguist decoding a constructed language called "Ladd cryptolect" from the Forgotten Languages blog.

Key facts about this language:
- It is RELEXIFIED ENGLISH: the grammar, syntax, word order, and punctuation are identical to English
- Only the vocabulary has been substituted — each conlang word maps to exactly one English word
- Numbers, proper nouns, and some technical terms are preserved in English
- The texts are typically derived from academic papers on topics like linguistics, philosophy, physics, and civilization

When you see a partially decoded sentence with [brackets] for known words and unmarked conlang tokens for unknown words, you should:
1. Use the English word order and grammar structure to determine the part of speech of each unknown token
2. Use the surrounding decoded words for semantic context
3. Propose the most likely English word for each unknown token
4. Be specific — prefer concrete translations over vague ones"""

SYSTEM_STONE = """You are a research librarian and computational linguist. You specialize in identifying source texts that have been "relexified" — where the vocabulary has been substituted but grammar, syntax, and structure are preserved.

Given a partially decoded text, your job is to identify the likely English-language source text (academic paper, book, article) that this text was derived from. Look for:
- Topic and domain clues from decoded words
- Sentence structure patterns
- Preserved technical terms, numbers, and proper nouns
- Bibliography entries or citations that appear in the original language"""


# ── Public API ──────────────────────────────────────────────────

def gap_fill_decode(
    raw_text: str,
    decoded_tokens: list[dict],
    context_english: str = "",
    post_title: str = "",
) -> dict:
    """
    Given a partially decoded conlang paragraph, ask the LLM to fill in
    the missing words and return proposed mappings.

    decoded_tokens: list of {original, decoded, mapped, confidence}
    Returns: {decoded_text, proposed_mappings: [{conlang, english, confidence, reasoning}]}
    """
    # Build the partially decoded text with markers
    parts = []
    unmapped_tokens = []
    for i, tok in enumerate(decoded_tokens):
        if tok.get("mapped"):
            parts.append(f"[{tok['decoded']}]")
        else:
            orig = tok["original"]
            # Skip punctuation
            if re.match(r'^[^\w]+$', orig):
                parts.append(orig)
            else:
                parts.append(f"{{{orig}}}")
                unmapped_tokens.append(orig)

    partial_text = " ".join(parts)

    if not unmapped_tokens:
        return {"decoded_text": " ".join(t.get("decoded") or t["original"] for t in decoded_tokens), "proposed_mappings": []}

    prompt = f"""Here is a partially decoded Ladd cryptolect paragraph. Words in [brackets] are already decoded to English. Words in {{braces}} are still unknown and need to be decoded.

{"Title context: " + post_title if post_title else ""}
{"Surrounding English text: " + context_english[:500] if context_english else ""}

Partially decoded text:
{partial_text}

Remember: word order is IDENTICAL to English. Each {{unknown}} maps to exactly one English word.

For each unknown token in braces, propose the most likely English translation. Return your answer as a JSON object with this exact format:
{{
  "full_translation": "the complete paragraph translated to English",
  "mappings": [
    {{"conlang": "token", "english": "word", "confidence": 0.7, "reasoning": "brief explanation"}}
  ]
}}

Only include mappings where you have reasonable confidence (>0.3). Set confidence based on how certain you are:
- 0.8+ : Very clear from grammar and context
- 0.6-0.8 : Likely based on position and surrounding words
- 0.4-0.6 : Plausible guess from limited context
- 0.3-0.4 : Speculative"""

    response = _call_llm(prompt, system=SYSTEM_DECODER)

    # Parse JSON from response
    try:
        # Extract JSON block if wrapped in markdown
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group(1))
        else:
            # Try parsing the whole response as JSON
            result = json.loads(response)
    except json.JSONDecodeError:
        # Try to extract just the mappings
        result = {
            "full_translation": response,
            "mappings": [],
        }

    return result


def stone_match(
    decoded_paragraphs: list[str],
    post_title: str = "",
    labels: list[str] = None,
    bibliography: list[str] = None,
) -> dict:
    """
    Given partially decoded paragraphs, try to identify the source text.

    Returns: {candidates: [{title, author, year, confidence, reasoning}]}
    """
    text_block = "\n\n".join(decoded_paragraphs[:5])  # First 5 paragraphs

    prompt = f"""Analyze this partially decoded text from the Forgotten Languages blog. The original was an English academic text that has been "relexified" (vocabulary substituted, grammar preserved).

Post title: {post_title or "Unknown"}
Labels: {', '.join(labels or [])}

Decoded paragraphs (words in [brackets] are known English, other words are still in the conlang):
{text_block}

{"Bibliography entries found in this post:" if bibliography else ""}
{chr(10).join(bibliography[:10]) if bibliography else ""}

Based on the topic, preserved terms, structure, and any bibliography clues, identify the most likely English source text(s) this was derived from.

Return as JSON:
{{
  "topic_analysis": "Brief analysis of what this text is about",
  "candidates": [
    {{
      "title": "Likely paper/book title",
      "author": "Author if identifiable",
      "year": 2000,
      "confidence": 0.6,
      "reasoning": "Why this is a likely match",
      "search_query": "A Google Scholar search query to find this paper"
    }}
  ]
}}"""

    response = _call_llm(prompt, system=SYSTEM_STONE, temperature=0.4)

    try:
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        return json.loads(response)
    except json.JSONDecodeError:
        return {"topic_analysis": response, "candidates": []}


def bulk_propose_mappings(
    token_contexts: dict[str, list[str]],
    existing_mappings: dict[str, str],
) -> list[dict]:
    """
    Given a set of unmapped tokens with their corpus contexts,
    propose English mappings in bulk.

    token_contexts: {token: [context1, context2, ...]}
    existing_mappings: {conlang: english} for reference
    Returns: [{conlang, english, confidence, reasoning}]
    """
    # Build context examples
    examples = []
    for token, contexts in list(token_contexts.items())[:20]:  # Max 20 tokens per call
        ctx_samples = contexts[:3]  # 3 contexts per token
        examples.append(f"Token: {token} (appears in {len(contexts)} posts)\n" +
                       "\n".join(f"  Context: ...{c}..." for c in ctx_samples))

    known = "\n".join(f"  {k} = {v}" for k, v in list(existing_mappings.items())[:30])

    prompt = f"""You are decoding the Ladd cryptolect. Here are some already-known mappings for reference:
{known}

For each of the following unmapped tokens, I'm showing sample contexts from across the corpus. The word order is identical to English. Propose the most likely English translation for each.

{chr(10).join(examples)}

Return as a JSON array:
[
  {{"conlang": "token", "english": "proposed_word", "confidence": 0.6, "reasoning": "brief explanation"}}
]

Only include tokens where you can make a reasonable guess (confidence > 0.3)."""

    response = _call_llm(prompt, system=SYSTEM_DECODER)

    try:
        json_match = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        return json.loads(response)
    except json.JSONDecodeError:
        return []


def morphological_analysis(
    known_mappings: dict[str, str],
    token_list: list[str],
) -> list[dict]:
    """
    Analyze morphological patterns: if 'lólágwíe' = 'language',
    does 'lólágwíes' = 'languages'? Find suffix/prefix patterns.
    """
    known_str = "\n".join(f"  {k} = {v}" for k, v in known_mappings.items())
    tokens_str = ", ".join(token_list[:100])

    prompt = f"""Analyze morphological patterns in the Ladd cryptolect.

Known mappings:
{known_str}

Here are unmapped tokens from the corpus:
{tokens_str}

Look for:
1. Tokens that appear to be inflected/derived forms of known words (e.g., plural -s, verb conjugations)
2. Recurring suffixes or prefixes that might map to English morphology
3. Compound words that combine known roots

Return as JSON:
{{
  "patterns": [
    {{"pattern": "-s suffix", "english_equivalent": "plural", "examples": ["word1 -> word1s"], "confidence": 0.7}}
  ],
  "derived_mappings": [
    {{"conlang": "token", "english": "proposed", "base_form": "known_token", "derivation": "plural", "confidence": 0.6}}
  ]
}}"""

    response = _call_llm(prompt, system=SYSTEM_DECODER, temperature=0.2)

    try:
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        return json.loads(response)
    except json.JSONDecodeError:
        return {"patterns": [], "derived_mappings": []}
