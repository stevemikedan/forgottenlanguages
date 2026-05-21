import asyncio
import re
import unicodedata
from datetime import datetime
from typing import List, Tuple, Optional, Dict, Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import (
    Post, PostSection, PostVariant, TokenOccurrence, Dictionary, Variant
)

settings = get_settings()

# Known FL variant labels mapped to internal names
VARIANT_LABEL_MAP = {
    "Ladd cryptolect": "ladd",
    "LAAD": "ladd",
    "Cassini Diskus": "cassini_b",
    "Eddag": "eddag",
    "Naoed": "naoed",
    "Nura": "nura",
    "Laari": "laari",
    "Defense": "defense",
    "NodeSpaces": "nodespaces",
    "Philosophy of Language": "philosophy_of_language",
}

# Diacritical fingerprints for variant detection fallback
VARIANT_DIACRITICS = {
    "ladd": set("aeiosntrdlcughm"),
    "nura": {"sh", "zh", "kh", "aa", "ee"},
    "cassini_b": set("aeiounmtrdslgkhp"),
}

# Patterns indicating English text
ENGLISH_INDICATORS = [
    re.compile(r'\b(the|and|or|but|in|on|at|to|for|of|is|are|was|were|have|has|had|will|would|could|should|can|may|might|this|that|these|those|with|from|about|into|through|during|before|after|above|below|between|under|again|further|then|once)\b', re.IGNORECASE),
]

# Citation/bibliography patterns
CITATION_PATTERN = re.compile(
    r'(?:'
    r'(?:\d{4}[\.,;]?\s*(?:[A-Z][a-z]+))|'  # Year + Author
    r'(?:[A-Z][a-z]+(?:,?\s+(?:and|&)\s+[A-Z][a-z]+)*(?:,?\s+\d{4}))|'  # Author(s) + Year
    r'(?:(?:Vol|vol|pp|p)\.\s*\d+)|'  # Volume/page refs
    r'(?:ISBN|ISSN|DOI)\s*[:\s]'  # Standard identifiers
    r')',
    re.MULTILINE
)


# Character sets for script-based variant detection
# Standard Ladd diacriticals and special chars
LADD_SPECIAL = set("àáèéìíòóùúşţżġĵšžç")
LADD_SPECIAL.update(set("ÀÁÈÉÌÍÒÓÙÚŞŢŻĠĴŠŽÇ"))

# IPA / Cyrillic / Armenian / Greek characters that indicate non-Ladd
NON_LATIN_EXOTIC = set()
# IPA symbols
for _range in [(0x0250, 0x02AF), (0x1D00, 0x1D7F)]:
    NON_LATIN_EXOTIC.update(chr(c) for c in range(_range[0], _range[1] + 1))
# Cyrillic
for _range in [(0x0400, 0x04FF), (0x0500, 0x052F)]:
    NON_LATIN_EXOTIC.update(chr(c) for c in range(_range[0], _range[1] + 1))
# Armenian
NON_LATIN_EXOTIC.update(chr(c) for c in range(0x0530, 0x058F + 1))
# Greek (beyond common math symbols)
NON_LATIN_EXOTIC.update(chr(c) for c in range(0x0370, 0x03FF + 1))
# Arabic
ARABIC_CHARS = set(chr(c) for c in range(0x0600, 0x06FF + 1))
ARABIC_CHARS.update(chr(c) for c in range(0x0750, 0x077F + 1))
ARABIC_CHARS.update(chr(c) for c in range(0xFB50, 0xFDFF + 1))

# Specific exotic chars seen in FL non-Ladd posts
NON_LATIN_EXOTIC.update("ϰԏƿɿ")


def detect_script_variant(text: str) -> str:
    """
    Examine the character set of conlang text to classify the script variant.
    Returns: "ladd", "unknown", "nashta", or "none".
    """
    if not text or not text.strip():
        return "none"

    # Count character types
    ladd_special_count = 0
    non_latin_count = 0
    arabic_count = 0
    total_non_ascii = 0

    for ch in text:
        if ord(ch) <= 127:
            continue
        total_non_ascii += 1
        if ch in LADD_SPECIAL:
            ladd_special_count += 1
        elif ch in NON_LATIN_EXOTIC:
            non_latin_count += 1
        elif ch in ARABIC_CHARS:
            arabic_count += 1

    if total_non_ascii == 0:
        # Pure ASCII conlang text — could be many things, default to ladd
        # if it came with a Ladd label
        return "ladd"

    # Arabic script dominance
    if arabic_count > 5 and arabic_count > ladd_special_count:
        return "unknown"

    # IPA / Cyrillic / Armenian / Greek dominance
    if non_latin_count > 3 and non_latin_count > ladd_special_count:
        return "unknown"

    # Ladd special chars present
    if ladd_special_count > 0:
        return "ladd"

    # Has non-ASCII but not Ladd-typical — could be nashta (Romanian/Turkish)
    # Check for Romanian/Turkish chars without Ladd accents
    romanian_turkish = set("ăâîșțüöğ")
    rt_count = sum(1 for ch in text if ch.lower() in romanian_turkish)
    if rt_count > 0 and ladd_special_count == 0:
        return "nashta"

    return "ladd"


def has_citation_patterns(sections: list) -> bool:
    """
    Check if a post has bibliography sections or academic citation patterns
    in its English sections.
    """
    for section in sections:
        section_type = section.get("section_type", "")
        raw_text = section.get("raw_text", "")

        # Direct bibliography section
        if section_type == "bibliography":
            return True

        # Check English sections for citation patterns
        if section_type in ("english_inline", "english_quote"):
            text = raw_text

            # Parenthetical year references: (2004), (Smith 2003), (2019, p. 45)
            year_refs = re.findall(r'\(\s*(?:[A-Z][a-z]+(?:\s+(?:and|&)\s+[A-Z][a-z]+)*\s*,?\s*)?\d{4}[a-z]?(?:\s*,\s*(?:p\.|pp\.)\s*\d+(?:-\d+)?)?\s*\)', text)
            if len(year_refs) >= 2:
                return True

            # Journal / Press references
            academic_terms = re.findall(r'\b(?:Journal|University\s+Press|Proceedings|Vol\.|pp?\.\s*\d+|ISBN|ISSN|DOI|et\s+al\.)\b', text, re.IGNORECASE)
            if len(academic_terms) >= 2:
                return True

            # Numbered reference list pattern: [1] Author... or 1. Author (Year)
            ref_lines = re.findall(r'(?:^|\n)\s*\[?\d+\]?\.?\s+[A-Z][a-z]+', text)
            if len(ref_lines) >= 3:
                return True

    return False


async def scrape_variant_posts(
    variant_label: str,
    base_url: str,
    max_posts: Optional[int] = None,
) -> List[Tuple[str, str]]:
    """
    Scrape FL blog for posts with a given label.
    Returns list of (url, html) tuples.
    Uses httpx with rate limiting.
    """
    results = []
    search_url = f"{base_url}/search/label/{variant_label}"
    page_url = search_url

    async with httpx.AsyncClient(
        timeout=30.0,
        follow_redirects=True,
        headers={
            "User-Agent": "STONEBREAKER/1.0 (Research tool for constructed language analysis)"
        }
    ) as client:
        while page_url:
            await asyncio.sleep(settings.SCRAPE_DELAY)

            try:
                response = await client.get(page_url)
                response.raise_for_status()
            except httpx.HTTPError as e:
                break

            # Force UTF-8 decoding — FL blog serves UTF-8 but may not declare it in headers
            html_text = response.content.decode("utf-8", errors="replace")
            soup = BeautifulSoup(html_text, "lxml")

            # Find post links on the listing page
            post_links = set()
            for link in soup.select("h3.post-title a, h2.post-title a, .post-title a"):
                href = link.get("href")
                if href and "/20" in href:
                    post_links.add(href)

            # Also look for entry titles in the blog feed format
            for entry in soup.select(".post, .entry, article"):
                title_link = entry.select_one("a[href*='/20']")
                if title_link:
                    post_links.add(title_link["href"])

            # Fetch each post
            for post_url in post_links:
                if max_posts and len(results) >= max_posts:
                    return results

                full_url = urljoin(base_url, post_url) if not post_url.startswith("http") else post_url

                await asyncio.sleep(settings.SCRAPE_DELAY)
                try:
                    post_response = await client.get(full_url)
                    post_response.raise_for_status()
                    post_html = post_response.content.decode("utf-8", errors="replace")
                    results.append((full_url, post_html))
                except httpx.HTTPError:
                    continue

            # Look for next page link
            next_link = soup.select_one("a.blog-pager-older-link, #Blog1_blog-pager-older-link")
            if next_link and next_link.get("href"):
                page_url = next_link["href"]
                if not page_url.startswith("http"):
                    page_url = urljoin(base_url, page_url)
            else:
                page_url = None

            if max_posts and len(results) >= max_posts:
                break

    return results


def parse_post_html(html: str, url: str) -> Dict[str, Any]:
    """
    Parse a post's HTML using BeautifulSoup.
    Extract title, date, author, labels.
    Identify sections: English block quotes, bibliography, images, conlang paragraphs.
    Returns structured data.
    """
    soup = BeautifulSoup(html, "lxml")

    # Extract title
    title = None
    title_el = soup.select_one("h3.post-title, h2.post-title, .post-title")
    if title_el:
        title = title_el.get_text(strip=True)
    if not title:
        title_el = soup.select_one("title")
        if title_el:
            title = title_el.get_text(strip=True).split(":")[0].strip()

    # Extract date
    post_date = None
    date_el = soup.select_one(".date-header, .published, time[datetime]")
    if date_el:
        date_text = date_el.get("datetime", "") or date_el.get_text(strip=True)
        post_date = _parse_date(date_text)

    # Extract author
    author = None
    author_el = soup.select_one(".post-author, .author, .vcard .fn")
    if author_el:
        author = author_el.get_text(strip=True)

    # Extract labels
    labels = []
    for label_el in soup.select(".post-labels a, .post-tags a, a[rel='tag']"):
        label_text = label_el.get_text(strip=True)
        if label_text:
            labels.append(label_text)

    # Extract sections from post body
    post_body = soup.select_one(".post-body, .entry-content, .post-content, article")
    sections = []

    if post_body:
        section_order = 0

        # Process each child element
        for element in post_body.children:
            if isinstance(element, Tag):
                section_data = _classify_element(element, section_order)
                if section_data:
                    sections.append(section_data)
                    section_order += 1
            elif hasattr(element, 'strip') and element.strip():
                # Text node
                text = element.strip()
                if text:
                    section_type = _classify_text(text)
                    sections.append({
                        "section_order": section_order,
                        "section_type": section_type,
                        "raw_text": text,
                    })
                    section_order += 1

    return {
        "url": url,
        "title": title,
        "date": post_date,
        "author": author,
        "labels": labels,
        "raw_html": html,
        "sections": sections,
    }


def _parse_date(date_text: str) -> Optional[Any]:
    """Attempt to parse various date formats from FL blog."""
    from datetime import date as date_type
    import re as re_mod

    if not date_text:
        return None

    # Try ISO format first
    iso_match = re_mod.match(r'(\d{4})-(\d{1,2})-(\d{1,2})', date_text)
    if iso_match:
        try:
            return date_type(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        except ValueError:
            pass

    # Try common blog date formats
    for fmt in ["%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%Y/%m/%d"]:
        try:
            from datetime import datetime as dt
            parsed = dt.strptime(date_text.strip(), fmt)
            return parsed.date()
        except ValueError:
            continue

    return None


def _classify_element(element: Tag, section_order: int) -> Optional[Dict[str, Any]]:
    """Classify an HTML element into a section type."""
    tag_name = element.name.lower() if element.name else ""
    text = element.get_text(strip=True)

    if not text and tag_name != "img":
        # No text, but check if there's an embedded image
        img = element.select_one("img") if hasattr(element, 'select_one') else None
        if img:
            src = img.get("src", "")
            alt = img.get("alt", "")
            return {
                "section_order": section_order,
                "section_type": "image",
                "raw_text": src or alt or "[image]",
            }
        return None

    # Image handling: FL blog <p> tags often contain both <img> and conlang text.
    # If there's meaningful text alongside the image, prioritize the text content.
    if tag_name == "img":
        src = element.get("src", "")
        alt = element.get("alt", "")
        return {
            "section_order": section_order,
            "section_type": "image",
            "raw_text": src or alt or "[image]",
        }

    if element.select_one("img") and text:
        # Element has both image(s) and text — extract text, skip the image
        # The text is the conlang content; images are decorative/structural
        pass  # Fall through to text classification below

    # Blockquote = English quote
    if tag_name == "blockquote":
        return {
            "section_order": section_order,
            "section_type": "english_quote",
            "raw_text": text,
        }

    # Headings
    if tag_name in ("h1", "h2", "h3", "h4", "h5", "h6"):
        return {
            "section_order": section_order,
            "section_type": "title",
            "raw_text": text,
        }

    # Check for italic English inline
    italic_els = element.select("em, i")
    if italic_els:
        italic_text = " ".join(el.get_text(strip=True) for el in italic_els)
        if _is_english(italic_text) and len(italic_text) > 20:
            return {
                "section_order": section_order,
                "section_type": "english_inline",
                "raw_text": text,
            }

    # Bibliography detection
    if _is_bibliography(text):
        return {
            "section_order": section_order,
            "section_type": "bibliography",
            "raw_text": text,
        }

    # Default: classify the text content
    section_type = _classify_text(text)
    return {
        "section_order": section_order,
        "section_type": section_type,
        "raw_text": text,
    }


def _classify_text(text: str) -> str:
    """Classify a text block as conlang, english, or anchor."""
    if not text or len(text.strip()) < 3:
        return "metadata"

    if _is_english(text):
        return "english_inline"

    if _is_bibliography(text):
        return "bibliography"

    # If it has mostly non-English words, classify as conlang
    return "conlang"


def _is_english(text: str) -> bool:
    """Check if text is predominantly English."""
    words = text.split()
    if not words:
        return False

    english_count = 0
    for pattern in ENGLISH_INDICATORS:
        english_count += len(pattern.findall(text))

    # If more than 30% of words match English function words, it's English
    ratio = english_count / len(words) if words else 0
    return ratio > 0.15


def _is_bibliography(text: str) -> bool:
    """Check if text looks like a bibliography/citation."""
    matches = CITATION_PATTERN.findall(text)
    lines = text.strip().split("\n")

    # Multiple citation-like patterns or structured reference format
    if len(matches) >= 2:
        return True

    # Check for numbered reference list
    numbered_refs = sum(1 for line in lines if re.match(r'^\s*\[?\d+\]?\.?\s+', line))
    if numbered_refs >= 2:
        return True

    return False


def extract_anchors(text: str) -> List[Dict[str, Any]]:
    """
    Find preserved English in conlang text:
    numbers, proper nouns, technical terms, parenthetical glosses.
    """
    anchors = []

    # Numbers (including dates, decimals)
    for match in re.finditer(r'\b\d+(?:\.\d+)?(?:\s*(?:km|m|cm|mm|kg|g|MHz|GHz|Hz|dB))?(?:\s*%)?', text):
        anchors.append({
            "type": "number",
            "text": match.group(),
            "position": match.start(),
        })

    # Parenthetical glosses: (English text)
    for match in re.finditer(r'\(([^)]+)\)', text):
        inner = match.group(1)
        if _is_english(inner) or re.match(r'^[A-Z]', inner):
            anchors.append({
                "type": "gloss",
                "text": inner,
                "position": match.start(),
            })

    # Proper nouns (capitalized words not at sentence start, multi-word sequences)
    for match in re.finditer(r'(?<=[a-z\s])\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', text):
        anchors.append({
            "type": "proper_noun",
            "text": match.group(),
            "position": match.start(),
        })

    # Technical terms in quotes
    for match in re.finditer(r'"([^"]+)"', text):
        anchors.append({
            "type": "quoted_term",
            "text": match.group(1),
            "position": match.start(),
        })

    # Acronyms
    for match in re.finditer(r'\b([A-Z]{2,})\b', text):
        anchors.append({
            "type": "acronym",
            "text": match.group(),
            "position": match.start(),
        })

    return anchors


def tokenize_section(text: str, variant: str) -> List[Tuple[str, str]]:
    """
    Split text into tokens, normalize (lowercase, strip trailing punctuation,
    preserve diacriticals). Returns list of (raw, normalized) tuples.
    """
    tokens = []

    # Split on whitespace and common delimiters
    raw_tokens = re.findall(r'[^\s,;:!?\.\(\)\[\]"]+', text)

    for raw in raw_tokens:
        # Skip pure numbers, URLs, etc.
        if re.match(r'^\d+$', raw):
            continue
        if raw.startswith("http"):
            continue

        # Normalize: lowercase, strip leading/trailing punctuation, preserve diacriticals
        normalized = raw.lower()

        # Strip leading punctuation
        normalized = re.sub(r'^[^\w\u00C0-\u024F]+', '', normalized)
        # Strip trailing punctuation but preserve diacriticals
        normalized = re.sub(r'[^\w\u00C0-\u024F]+$', '', normalized)

        if normalized and len(normalized) > 0:
            tokens.append((raw, normalized))

    return tokens


def detect_variant(labels: List[str], text: str = "") -> Optional[str]:
    """
    Determine variant from labels, fall back to diacritical fingerprinting.
    """
    # First try label matching
    if labels:
        for label in labels:
            label_clean = label.strip()
            if label_clean in VARIANT_LABEL_MAP:
                return VARIANT_LABEL_MAP[label_clean]
            # Case-insensitive match
            for known_label, variant_name in VARIANT_LABEL_MAP.items():
                if label_clean.lower() == known_label.lower():
                    return variant_name

    # Fallback: diacritical fingerprinting
    if text:
        # Count unique non-ASCII characters
        non_ascii = set()
        for ch in text:
            if ord(ch) > 127:
                non_ascii.add(ch)

        # Simple heuristic based on character sets
        # TODO: Implement more sophisticated diacritical fingerprinting
        # based on character frequency distributions per variant

        text_lower = text.lower()

        # Check for specific diacritical patterns
        if any(c in text for c in "\u0161\u010d\u017e"):  # sh, ch, zh diacritics
            return "nura"
        if any(c in text for c in "\u00e4\u00f6\u00fc\u00df"):  # German-like
            return "eddag"
        if any(c in text for c in "\u0101\u0113\u012b\u014d\u016b"):  # macrons
            return "laari"

    return None


async def apply_dictionary_to_post(post_id: int, db: AsyncSession) -> float:
    """
    Apply existing dictionary mappings to all conlang sections of a post.
    Updates decoded_text and decode_progress.
    Returns the new decode_progress value.
    """
    # Get the post with sections
    post_result = await db.execute(
        select(Post).where(Post.id == post_id)
    )
    post = post_result.scalar_one_or_none()
    if not post:
        return 0.0

    # Get all conlang sections
    sections_result = await db.execute(
        select(PostSection).where(
            PostSection.post_id == post_id,
            PostSection.section_type == "conlang"
        ).order_by(PostSection.section_order)
    )
    sections = sections_result.scalars().all()

    if not sections:
        return 0.0

    # Get post variants
    variants_result = await db.execute(
        select(PostVariant.variant).where(PostVariant.post_id == post_id)
    )
    variant_names = [r[0] for r in variants_result.all()]

    total_tokens = 0
    mapped_tokens = 0

    for section in sections:
        variant = section.variant or (variant_names[0] if variant_names else None)
        if not variant:
            continue

        # Get dictionary for this variant
        dict_result = await db.execute(
            select(Dictionary).where(Dictionary.variant == variant)
        )
        dict_entries = {entry.conlang: entry for entry in dict_result.scalars().all()}

        # Tokenize the section
        tokens = tokenize_section(section.raw_text, variant)
        decoded_parts = []
        section_mapped = 0

        for raw, normalized in tokens:
            total_tokens += 1
            if normalized in dict_entries:
                entry = dict_entries[normalized]
                decoded_parts.append(f"[{entry.english}]")
                mapped_tokens += 1

                # Update token occurrences with mapping
                await db.execute(
                    update(TokenOccurrence).where(
                        TokenOccurrence.section_id == section.id,
                        TokenOccurrence.token == normalized
                    ).values(
                        english_mapping=entry.english,
                        mapping_confidence=entry.confidence
                    )
                )
            else:
                decoded_parts.append(raw)

        # Update section decoded text
        section.decoded_text = " ".join(decoded_parts)
        if tokens:
            section.confidence = section_mapped / len(tokens)

    # Calculate and update decode progress
    progress = mapped_tokens / total_tokens if total_tokens > 0 else 0.0
    post.decode_progress = progress

    await db.flush()
    return progress


async def ingest_post(url: str, html: str, db: AsyncSession) -> Optional[Post]:
    """
    Full ingestion pipeline:
    parse -> create post -> create sections -> tokenize -> populate token_occurrences -> apply dictionary
    """
    # Parse the HTML
    parsed = parse_post_html(html, url)

    # Check if post already exists
    existing = await db.execute(
        select(Post).where(Post.url == url)
    )
    if existing.scalar_one_or_none():
        return None  # Already ingested

    # Detect script variant from conlang text
    conlang_text = " ".join(
        s["raw_text"] for s in parsed["sections"]
        if s.get("section_type") == "conlang"
    )
    script_variant = detect_script_variant(conlang_text)

    # Detect citations
    citations = has_citation_patterns(parsed["sections"])

    # Create the post
    post = Post(
        url=parsed["url"],
        title=parsed["title"],
        date=parsed["date"],
        author=parsed["author"],
        labels=parsed["labels"],
        raw_html=parsed["raw_html"],
        parsed_at=datetime.utcnow(),
        detected_variant=script_variant,
        has_citations=1 if citations else 0,
    )
    db.add(post)
    await db.flush()  # Get the post ID

    # Detect variant from labels
    variant_name = detect_variant(parsed["labels"], parsed["raw_html"][:2000] if parsed["raw_html"] else "")

    if variant_name:
        post_variant = PostVariant(
            post_id=post.id,
            variant=variant_name,
            confidence=1.0,
        )
        db.add(post_variant)

        # Update variant post count
        await db.execute(
            update(Variant).where(Variant.name == variant_name).values(
                post_count=Variant.post_count + 1
            )
        )

    # Create sections and token occurrences
    # Only index tokens for posts with Ladd script (avoid polluting index)
    should_index_tokens = (script_variant == "ladd")

    for section_data in parsed["sections"]:
        section = PostSection(
            post_id=post.id,
            section_order=section_data["section_order"],
            section_type=section_data["section_type"],
            variant=variant_name if section_data["section_type"] == "conlang" else None,
            raw_text=section_data["raw_text"],
        )
        db.add(section)
        await db.flush()  # Get section ID

        # Tokenize conlang sections — only for Ladd script posts
        if section_data["section_type"] == "conlang" and variant_name and should_index_tokens:
            tokens = tokenize_section(section_data["raw_text"], variant_name)

            for position, (raw, normalized) in enumerate(tokens):
                # Build context
                context_before = " ".join(t[0] for t in tokens[max(0, position-3):position])
                context_after = " ".join(t[0] for t in tokens[position+1:position+4])

                token_occ = TokenOccurrence(
                    token=normalized,
                    token_raw=raw,
                    variant=variant_name,
                    post_id=post.id,
                    section_id=section.id,
                    position=position,
                    context_before=context_before if context_before else None,
                    context_after=context_after if context_after else None,
                )
                db.add(token_occ)

    await db.flush()

    # Apply existing dictionary mappings
    if variant_name:
        await apply_dictionary_to_post(post.id, db)

    return post


async def calculate_decode_progress(post_id: int, db: AsyncSession) -> float:
    """Count mapped vs total tokens for a post."""
    total_result = await db.execute(
        select(func.count(TokenOccurrence.id)).where(
            TokenOccurrence.post_id == post_id
        )
    )
    total = total_result.scalar() or 0

    if total == 0:
        return 0.0

    mapped_result = await db.execute(
        select(func.count(TokenOccurrence.id)).where(
            TokenOccurrence.post_id == post_id,
            TokenOccurrence.english_mapping.isnot(None)
        )
    )
    mapped = mapped_result.scalar() or 0

    progress = mapped / total
    await db.execute(
        update(Post).where(Post.id == post_id).values(decode_progress=progress)
    )
    await db.flush()

    return progress
