"""
Seed data loader for STONEBREAKER.

Loads variant registry and initial dictionaries.
Run with: python -m seeds.seed_data
"""

import sys
import os
from datetime import datetime

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import get_settings
from app.database import Base
from app.models.models import Variant, Dictionary

settings = get_settings()


# ============================================================
# Variant Registry
# ============================================================
VARIANTS = [
    {
        "name": "ladd",
        "fl_label": "Ladd cryptolect",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": None,
        "notes": "Most frequently occurring FL variant. High structural regularity.",
        "script": "latin",
    },
    {
        "name": "nura",
        "fl_label": "Nura",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": "sh, zh, kh, aa, ee",
        "notes": "Second most common variant. Uses digraphs for post-alveolar fricatives.",
        "script": "latin",
    },
    {
        "name": "cassini_b",
        "fl_label": "Cassini Diskus",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": None,
        "notes": "Named after Cassini. Appears in space/planetary science contexts.",
        "script": "latin",
    },
    {
        "name": "eddag",
        "fl_label": "Eddag",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": "ae, oe, ue",
        "notes": "Germanic-influenced diacritical patterns.",
        "script": "latin",
    },
    {
        "name": "naoed",
        "fl_label": "Naoed",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": None,
        "notes": "Less frequent variant. Limited corpus.",
        "script": "latin",
    },
    {
        "name": "laari",
        "fl_label": "Laari",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": "macrons: aa, ee, ii, oo, uu",
        "notes": "Uses macron-like vowel lengthening. Appears in philosophical contexts.",
        "script": "latin",
    },
    {
        "name": "defense",
        "fl_label": "Defense",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": None,
        "notes": "Appears in military/defense analysis posts.",
        "script": "latin",
    },
    {
        "name": "nodespaces",
        "fl_label": "NodeSpaces",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": None,
        "notes": "Technical/computational topic area.",
        "script": "latin",
    },
    {
        "name": "philosophy_of_language",
        "fl_label": "Philosophy of Language",
        "post_count": 0,
        "dictionary_size": 0,
        "avg_confidence": 0,
        "diacritical_set": None,
        "notes": "Metalinguistic topic area. Posts about language itself.",
        "script": "latin",
    },
]


# ============================================================
# Ladd Dictionary (29 entries)
# ============================================================
LADD_DICTIONARY = [
    # From spec: decoding "Fw geifad ira iro"
    {"conlang": "fw", "english": "the", "confidence": 0.95, "signal": "function"},
    {"conlang": "ira", "english": "of", "confidence": 0.92, "signal": "function"},
    {"conlang": "işa", "english": "and", "confidence": 0.92, "signal": "function"},
    {"conlang": "šiz", "english": "is/it", "confidence": 0.90, "signal": "function"},
    {"conlang": "eţa", "english": "not", "confidence": 0.85, "signal": "function"},
    {"conlang": "deh", "english": "that/which", "confidence": 0.82, "signal": "function"},
    {"conlang": "sif", "english": "at/with/per", "confidence": 0.80, "signal": "function"},
    {"conlang": "def", "english": "will", "confidence": 0.80, "signal": "function"},
    {"conlang": "gim", "english": "a/one", "confidence": 0.78, "signal": "function"},
    {"conlang": "ri", "english": "to/of", "confidence": 0.78, "signal": "function"},
    {"conlang": "ena", "english": "in/on", "confidence": 0.78, "signal": "function"},
    {"conlang": "zen", "english": "when/as", "confidence": 0.78, "signal": "function"},
    {"conlang": "em", "english": "if/for", "confidence": 0.75, "signal": "function"},
    {"conlang": "fofdin", "english": "would be/will be", "confidence": 0.88, "signal": "grammar"},
    {"conlang": "eġehes", "english": "be/become", "confidence": 0.62, "signal": "grammar"},
    {"conlang": "wrnwr", "english": "they/it", "confidence": 0.62, "signal": "grammar"},
    {"conlang": "saida", "english": "one/person", "confidence": 0.68, "signal": "grammar"},
    {"conlang": "vaše", "english": "speed/velocity", "confidence": 0.90, "signal": "context"},
    {"conlang": "seddad", "english": "time", "confidence": 0.88, "signal": "context"},
    {"conlang": "vaiżu", "english": "ship/spacecraft", "confidence": 0.85, "signal": "context"},
    {"conlang": "genw", "english": "light/travel", "confidence": 0.82, "signal": "context"},
    {"conlang": "wailgyd", "english": "spacecraft/vehicle", "confidence": 0.80, "signal": "domain"},
    {"conlang": "ouniż", "english": "propulsion/engines", "confidence": 0.72, "signal": "domain"},
    {"conlang": "wiou", "english": "time/period", "confidence": 0.68, "signal": "domain"},
    {"conlang": "iro", "english": "time", "confidence": 0.78, "signal": "context"},
    {"conlang": "wdi", "english": "past", "confidence": 0.65, "signal": "context"},
    {"conlang": "nidi", "english": "present", "confidence": 0.65, "signal": "context"},
    {"conlang": "dwsw", "english": "future", "confidence": 0.65, "signal": "context"},
]


# ============================================================
# Nura Dictionary (21 entries)
# ============================================================
NURA_DICTIONARY = [
    # From spec: decoding "Understanding Technological Inevitabilities"
    {"conlang": "da", "english": "the", "confidence": 0.95, "signal": "function"},
    {"conlang": "dy", "english": "and", "confidence": 0.92, "signal": "function"},
    {"conlang": "ish", "english": "is", "confidence": 0.93, "signal": "function"},
    {"conlang": "kealir", "english": "of", "confidence": 0.92, "signal": "function"},
    {"conlang": "mwyf", "english": "to/for", "confidence": 0.88, "signal": "function"},
    {"conlang": "hadēm", "english": "it/this", "confidence": 0.88, "signal": "grammar"},
    {"conlang": "nāske", "english": "will/can", "confidence": 0.82, "signal": "grammar"},
    {"conlang": "meydaen", "english": "that", "confidence": 0.82, "signal": "grammar"},
    {"conlang": "āsamne", "english": "in/within", "confidence": 0.78, "signal": "grammar"},
    {"conlang": "maymur", "english": "space", "confidence": 0.90, "signal": "domain"},
    {"conlang": "ēattcymid", "english": "weaponization", "confidence": 0.88, "signal": "context"},
    {"conlang": "cydemda", "english": "combat", "confidence": 0.78, "signal": "domain"},
    {"conlang": "lālke", "english": "operations", "confidence": 0.76, "signal": "domain"},
    {"conlang": "nāmem", "english": "nations/states", "confidence": 0.78, "signal": "context"},
    {"conlang": "āsaysheish", "english": "in", "confidence": 0.82, "signal": "context"},
    {"conlang": "āsanir", "english": "from", "confidence": 0.80, "signal": "context"},
    {"conlang": "mifem", "english": "through", "confidence": 0.80, "signal": "context"},
    {"conlang": "begeaf", "english": "century", "confidence": 0.92, "signal": "context"},
    {"conlang": "wyfemta", "english": "years", "confidence": 0.82, "signal": "context"},
    {"conlang": "daydke", "english": "land/ground", "confidence": 0.62, "signal": "domain"},
    {"conlang": "mam", "english": "sea/maritime", "confidence": 0.60, "signal": "domain"},
]


# ============================================================
# Laari Dictionary (8 entries)
# ============================================================
LAARI_DICTIONARY = [
    # From spec: decoding the cogenesis cluster
    {"conlang": "leys", "english": "the", "confidence": 0.95, "signal": "function"},
    {"conlang": "šida", "english": "and", "confidence": 0.94, "signal": "function"},
    {"conlang": "visu", "english": "to", "confidence": 0.92, "signal": "function"},
    {"conlang": "fae", "english": "of", "confidence": 0.91, "signal": "function"},
    {"conlang": "dai", "english": "in", "confidence": 0.88, "signal": "grammar"},
    {"conlang": "ehof", "english": "is", "confidence": 0.85, "signal": "grammar"},
    {"conlang": "mamna", "english": "mechanism", "confidence": 0.88, "signal": "context"},
    {"conlang": "woois", "english": "consciousness", "confidence": 0.80, "signal": "context"},
]


def seed_database():
    """Load seed data into the database using synchronous SQLAlchemy."""
    print("STONEBREAKER Seed Loader")
    print("=" * 50)

    # Create synchronous engine
    sync_engine = create_engine(settings.SYNC_DATABASE_URL, echo=False)

    # Create all tables
    print("Creating tables...")
    Base.metadata.create_all(sync_engine)
    print("Tables created.")

    with Session(sync_engine) as session:
        # Seed variants
        print("\nSeeding variant registry...")
        for variant_data in VARIANTS:
            existing = session.execute(
                text("SELECT id FROM variants WHERE name = :name"),
                {"name": variant_data["name"]}
            ).fetchone()

            if existing:
                print(f"  Variant '{variant_data['name']}' already exists, skipping.")
                continue

            variant = Variant(**variant_data)
            session.add(variant)
            print(f"  Added variant: {variant_data['name']} (label: {variant_data['fl_label']})")

        session.commit()
        print(f"Variant registry: {len(VARIANTS)} variants configured.")

        # Seed Ladd dictionary
        print("\nSeeding Ladd dictionary...")
        ladd_count = _seed_variant_dictionary(session, "ladd", LADD_DICTIONARY)
        print(f"Ladd dictionary: {ladd_count} entries loaded.")

        # Seed Nura dictionary
        print("\nSeeding Nura dictionary...")
        nura_count = _seed_variant_dictionary(session, "nura", NURA_DICTIONARY)
        print(f"Nura dictionary: {nura_count} entries loaded.")

        # Seed Laari dictionary
        print("\nSeeding Laari dictionary...")
        laari_count = _seed_variant_dictionary(session, "laari", LAARI_DICTIONARY)
        print(f"Laari dictionary: {laari_count} entries loaded.")

        # Update variant stats
        print("\nUpdating variant statistics...")
        _update_variant_stats(session)

        session.commit()
        print("\n" + "=" * 50)
        print("Seed loading complete!")
        print(f"  Variants: {len(VARIANTS)}")
        print(f"  Ladd entries: {ladd_count}")
        print(f"  Nura entries: {nura_count}")
        print(f"  Laari entries: {laari_count}")
        print(f"  Total dictionary entries: {ladd_count + nura_count + laari_count}")


def _seed_variant_dictionary(session: Session, variant: str, entries: list) -> int:
    """Seed dictionary entries for a variant. Returns count of entries added."""
    count = 0
    for entry_data in entries:
        existing = session.execute(
            text(
                "SELECT id FROM dictionary "
                "WHERE variant = :variant AND conlang = :conlang AND english = :english"
            ),
            {"variant": variant, "conlang": entry_data["conlang"], "english": entry_data["english"]}
        ).fetchone()

        if existing:
            continue

        entry = Dictionary(
            variant=variant,
            conlang=entry_data["conlang"],
            english=entry_data["english"],
            confidence=entry_data["confidence"],
            signal=entry_data["signal"],
            notes=entry_data.get("notes"),
            occurrence_count=0,
            confirmed=False,
        )
        session.add(entry)
        count += 1

    session.flush()
    return count


def _update_variant_stats(session: Session):
    """Update variant dictionary_size and avg_confidence from actual data."""
    for variant_data in VARIANTS:
        name = variant_data["name"]

        count_row = session.execute(
            text("SELECT COUNT(*) FROM dictionary WHERE variant = :v"),
            {"v": name}
        ).fetchone()
        dict_count = count_row[0] if count_row else 0

        avg_row = session.execute(
            text("SELECT AVG(confidence) FROM dictionary WHERE variant = :v"),
            {"v": name}
        ).fetchone()
        avg_conf = float(avg_row[0]) if avg_row and avg_row[0] else 0.0

        session.execute(
            text(
                "UPDATE variants SET dictionary_size = :dc, avg_confidence = :ac "
                "WHERE name = :name"
            ),
            {"dc": dict_count, "ac": round(avg_conf, 4), "name": name}
        )

    session.flush()


if __name__ == "__main__":
    seed_database()
