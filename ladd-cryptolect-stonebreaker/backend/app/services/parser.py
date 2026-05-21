"""
FL post parser: separates English, conlang, anchors, and bibliography sections.

Heuristics:
- Quoted text ("...") that is clearly English → english section
- Lines with mostly ASCII + common English words → english
- Lines with Ladd diacriticals (ţ, ş, ż, ġ, ĵ, etc.) → conlang
- Bibliography lines (author names, years, journal titles) → bibliography
- Image tags → image
- Numbers, proper nouns, URLs left in place → anchors embedded in conlang
"""

import re
import unicodedata
from bs4 import BeautifulSoup


# Ladd-specific diacritical characters that rarely appear in English
LADD_CHARS = set("ţşżġĵšžçéèêëàâùûîïôöüäñíáòìóúāēīōūăĕ")
# Common short English words for detection
ENGLISH_MARKERS = {
    "the", "and", "of", "is", "in", "to", "a", "that", "it", "for",
    "was", "on", "are", "as", "with", "his", "they", "be", "at", "one",
    "have", "this", "from", "or", "an", "but", "not", "by", "she", "he",
    "we", "you", "do", "if", "will", "each", "about", "how", "up",
    "their", "which", "can", "said", "there", "use", "your", "see",
    "other", "than", "then", "now", "only", "its", "also", "after",
    "could", "should", "would", "has", "had", "been", "did", "may",
    "into", "some", "when", "what", "who", "were", "no", "more",
}

BIBLIOGRAPHY_PATTERN = re.compile(
    r'^\s*[\w\.\-,\s]+\(\d{4}\)|'
    r'^\s*\d+\.\s+[\w\.\-,\s]+,\s+"|'
    r'^\s*[\w\.\-]+,\s+[\w\.]+\s+\(\d{4}\)',
    re.MULTILINE
)


def has_ladd_chars(text: str) -> bool:
    """Check if text contains Ladd-specific diacritical characters."""
    return any(c in LADD_CHARS for c in text.lower())


def english_word_ratio(text: str) -> float:
    """Fraction of words in text that are common English words."""
    words = re.findall(r"[a-zA-Z]+", text.lower())
    if not words:
        return 0.0
    return sum(1 for w in words if w in ENGLISH_MARKERS) / len(words)


def is_bibliography_line(text: str) -> bool:
    """Detect bibliography-style lines."""
    return bool(BIBLIOGRAPHY_PATTERN.match(text.strip()))


def classify_block(text: str) -> str:
    """Classify a text block as english, conlang, bibliography, or anchor."""
    stripped = text.strip()
    if not stripped:
        return "english"

    # Bibliography detection
    if is_bibliography_line(stripped):
        return "bibliography"

    # If it's a quoted block that's mostly English
    if stripped.startswith('"') and stripped.endswith('"'):
        if english_word_ratio(stripped) > 0.3:
            return "english"

    # Check for Ladd diacriticals
    if has_ladd_chars(stripped):
        return "conlang"

    # If high ratio of English words, it's English
    ratio = english_word_ratio(stripped)
    if ratio > 0.25:
        return "english"

    # Short text without diacriticals — could be anchor or english
    words = stripped.split()
    if len(words) <= 3:
        return "anchor"

    # Default: if it has mostly non-ASCII or unfamiliar patterns, treat as conlang
    non_ascii = sum(1 for c in stripped if ord(c) > 127)
    if non_ascii > len(stripped) * 0.05:
        return "conlang"

    return "english"


INLINE_TAGS = {"strong", "b", "em", "i", "u", "font", "span", "a", "sub", "sup", "small", "big", "s", "strike"}


def _unwrap_inline_tags(element):
    """
    Unwrap inline formatting tags (strong, font, span, etc.) so their
    text content merges seamlessly with the parent. This prevents
    get_text() from inserting separators at inline tag boundaries.

    Works on a copy to avoid mutating the original soup.
    """
    import copy as copy_module
    el = copy_module.copy(element)
    if not hasattr(el, 'find_all'):
        return el
    for tag in el.find_all(INLINE_TAGS):
        tag.unwrap()
    return el


def _extract_paragraphs(element) -> list[str]:
    """
    Extract paragraph texts from an HTML element without splitting at
    inline tags like <strong>, <font>, <span>, etc.

    Uses <br> tags as paragraph boundaries.
    Inline formatting tags are unwrapped so text flows naturally.
    """
    if not hasattr(element, 'find_all'):
        # Plain text node — return as single paragraph
        text = str(element).strip()
        return [text] if text else []

    el = _unwrap_inline_tags(element)

    if not hasattr(el, 'find_all'):
        text = str(el).strip()
        return [text] if text else []

    # Replace <br> tags with a paragraph break sentinel
    for br in el.find_all("br"):
        br.replace_with("\n\n")

    text = el.get_text().strip()

    # Collapse runs of spaces/tabs (but preserve newlines)
    text = re.sub(r'[ \t]+', ' ', text)

    # Split on double-newlines into paragraphs
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]

    return paragraphs


def parse_post_html(html: str) -> list[dict]:
    """
    Parse a FL blog post HTML into classified sections.

    Returns list of dicts: {section_type, raw_text, section_order}
    """
    soup = BeautifulSoup(html, "html.parser")

    # Find the post body — Blogger uses .post-body or .entry-content
    body = soup.find("div", class_="post-body") or soup.find("div", class_="entry-content")
    if not body:
        body = soup

    sections = []
    order = 0

    # Process child elements
    for element in body.children:
        # Standalone image (not wrapped in a paragraph with text)
        if element.name == "img":
            sections.append({
                "section_type": "image",
                "raw_text": str(element),
                "section_order": order,
            })
            order += 1
            continue

        if not hasattr(element, 'get_text'):
            text = str(element).strip()
            if not text:
                continue
            section_type = classify_block(text)
            sections.append({
                "section_type": section_type,
                "raw_text": text,
                "section_order": order,
            })
            order += 1
            continue

        # Check for image-only elements (no meaningful text)
        text_check = element.get_text(separator=" ").strip()
        if not text_check:
            if element.find("img"):
                sections.append({
                    "section_type": "image",
                    "raw_text": str(element),
                    "section_order": order,
                })
                order += 1
            continue

        # Extract paragraphs without splitting at inline formatting tags
        paragraphs = _extract_paragraphs(element)

        for para in paragraphs:
            section_type = classify_block(para)
            sections.append({
                "section_type": section_type,
                "raw_text": para,
                "section_order": order,
            })
            order += 1

    # Filter out empty/whitespace-only image placeholders (Blogger spacer divs)
    sections = [
        s for s in sections
        if not (s["section_type"] == "image" and not s["raw_text"].strip())
    ]

    # Merge consecutive sections of the same type
    merged = []
    for section in sections:
        if merged and merged[-1]["section_type"] == section["section_type"]:
            merged[-1]["raw_text"] += "\n" + section["raw_text"]
        else:
            merged.append(section)

    # Re-number
    for i, s in enumerate(merged):
        s["section_order"] = i

    return merged


def tokenize_conlang(text: str) -> list[str]:
    """
    Tokenize a conlang text block into individual tokens.
    Preserves punctuation as separate tokens.
    """
    # Split on whitespace, then separate punctuation
    raw_tokens = text.split()
    tokens = []
    for raw in raw_tokens:
        # Separate leading/trailing punctuation
        match = re.match(r'^([^\w]*)(.+?)([^\w]*)$', raw, re.UNICODE)
        if match:
            leading, word, trailing = match.groups()
            if leading:
                tokens.append(leading)
            tokens.append(word)
            if trailing:
                tokens.append(trailing)
        else:
            tokens.append(raw)
    return tokens


def normalize_token(token: str) -> str:
    """
    Normalize a Ladd token to canonical form.
    Lowercases and normalizes Unicode diacriticals.
    """
    return unicodedata.normalize("NFC", token.lower().strip())
