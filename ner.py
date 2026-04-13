"""
NER-based PII anonymisation.

Strips personally identifiable entities from text at display time using spaCy.
Entity labels targeted: PERSON, ORG, GPE, DATE, CARDINAL (phone-like), EMAIL.

Entities are replaced with consistent generic labels scoped to a single
anonymise_all() call — the same surface form always maps to the same label
across all documents and the narrative in one search result.
"""

import re
import spacy

_nlp = None  # lazy-loaded to avoid slow import at startup

_TARGET_LABELS = {"PERSON", "ORG", "GPE", "DATE", "CARDINAL"}

# spaCy doesn't detect EMAIL/PHONE as named entities — catch them with regex
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
_PHONE_RE = re.compile(r"(\+?\d[\d\s\-().]{7,}\d)")


def _get_nlp():
    global _nlp
    if _nlp is None:
        print("[ner] Loading spaCy model...")
        _nlp = spacy.load("en_core_web_sm")
        print("[ner] spaCy model ready")
    return _nlp


def anonymise_all(texts: list[str]) -> list[str]:
    """
    Anonymise a list of texts with a shared entity map so the same entity
    gets the same label across all texts.

    Returns the anonymised texts in the same order.
    """
    nlp = _get_nlp()

    # ── Build entity map across all texts ────────────────────────────────────
    entity_map: dict[str, str] = {}   # surface form → label
    counters: dict[str, int] = {}     # label type → count

    def _register(surface: str, label_type: str) -> None:
        key = surface.strip()
        if key and key not in entity_map:
            counters[label_type] = counters.get(label_type, 0) + 1
            entity_map[key] = f"[{label_type}_{counters[label_type]}]"

    for text in texts:
        # spaCy NER
        doc = nlp(text)
        for ent in doc.ents:
            if ent.label_ in _TARGET_LABELS:
                _register(ent.text, ent.label_)

        # Regex: emails and phone numbers
        for m in _EMAIL_RE.finditer(text):
            _register(m.group(), "EMAIL")
        for m in _PHONE_RE.finditer(text):
            _register(m.group(), "PHONE")

    # ── Apply substitutions (longest match first to avoid partial overlaps) ──
    sorted_entities = sorted(entity_map.items(), key=lambda x: len(x[0]), reverse=True)

    results = []
    for text in texts:
        for surface, label in sorted_entities:
            text = text.replace(surface, label)
        results.append(text)

    return results
