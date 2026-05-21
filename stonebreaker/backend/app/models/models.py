from datetime import date, datetime
from typing import Optional, List
from sqlalchemy import (
    Text, Float, Integer, Boolean, Date, DateTime, ForeignKey, Index,
    UniqueConstraint, func, JSON
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    author: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    labels: Mapped[Optional[List[str]]] = mapped_column(ARRAY(Text), nullable=True)
    raw_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parsed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    decode_progress: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    has_citations: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    detected_variant: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.utcnow
    )

    sections: Mapped[List["PostSection"]] = relationship(
        "PostSection", back_populates="post", cascade="all, delete-orphan",
        order_by="PostSection.section_order"
    )
    variants: Mapped[List["PostVariant"]] = relationship(
        "PostVariant", back_populates="post", cascade="all, delete-orphan"
    )
    token_occurrences: Mapped[List["TokenOccurrence"]] = relationship(
        "TokenOccurrence", back_populates="post", cascade="all, delete-orphan"
    )
    stone_matches: Mapped[List["StoneMatch"]] = relationship(
        "StoneMatch", back_populates="post", cascade="all, delete-orphan"
    )


class PostVariant(Base):
    __tablename__ = "post_variants"
    __table_args__ = (
        UniqueConstraint("post_id", "variant", name="uq_post_variant"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    variant: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, server_default="1.0")

    post: Mapped["Post"] = relationship("Post", back_populates="variants")


class PostSection(Base):
    __tablename__ = "post_sections"
    __table_args__ = (
        UniqueConstraint("post_id", "section_order", name="uq_post_section_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    section_order: Mapped[int] = mapped_column(Integer, nullable=False)
    section_type: Mapped[str] = mapped_column(Text, nullable=False)
    variant: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    decoded_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_approximation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    post: Mapped["Post"] = relationship("Post", back_populates="sections")
    token_occurrences: Mapped[List["TokenOccurrence"]] = relationship(
        "TokenOccurrence", back_populates="section", cascade="all, delete-orphan"
    )


class TokenOccurrence(Base):
    __tablename__ = "token_occurrences"
    __table_args__ = (
        Index("idx_token_variant", "token", "variant"),
        Index("idx_token_post", "post_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(Text, nullable=False)
    token_raw: Mapped[str] = mapped_column(Text, nullable=False)
    variant: Mapped[str] = mapped_column(Text, nullable=False)
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    section_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("post_sections.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    context_before: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    context_after: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    english_mapping: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mapping_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    post: Mapped["Post"] = relationship("Post", back_populates="token_occurrences")
    section: Mapped["PostSection"] = relationship(
        "PostSection", back_populates="token_occurrences"
    )


class Dictionary(Base):
    __tablename__ = "dictionary"
    __table_args__ = (
        UniqueConstraint("variant", "conlang", "english", name="uq_dictionary_entry"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    variant: Mapped[str] = mapped_column(Text, nullable=False)
    conlang: Mapped[str] = mapped_column(Text, nullable=False)
    english: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5, server_default="0.5")
    signal: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    sources: Mapped[List["DictionarySource"]] = relationship(
        "DictionarySource", back_populates="dictionary", cascade="all, delete-orphan"
    )


class DictionaryCandidate(Base):
    __tablename__ = "dictionary_candidates"
    __table_args__ = (
        UniqueConstraint("variant", "conlang", "english", name="uq_candidate_entry"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    variant: Mapped[str] = mapped_column(Text, nullable=False)
    conlang: Mapped[str] = mapped_column(Text, nullable=False)
    english: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    signal: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejected: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class DictionarySource(Base):
    __tablename__ = "dictionary_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dictionary_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dictionary.id", ondelete="CASCADE"), nullable=False
    )
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    section_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("post_sections.id"), nullable=True
    )
    context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.utcnow
    )

    dictionary: Mapped["Dictionary"] = relationship("Dictionary", back_populates="sources")


class CrossVariantLink(Base):
    __tablename__ = "cross_variant_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_variant: Mapped[str] = mapped_column(Text, nullable=False)
    source_token: Mapped[str] = mapped_column(Text, nullable=False)
    target_variant: Mapped[str] = mapped_column(Text, nullable=False)
    target_token: Mapped[str] = mapped_column(Text, nullable=False)
    english: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Stone(Base):
    __tablename__ = "stones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_type: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    external_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    full_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, default="candidate", server_default="candidate")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), default=datetime.utcnow
    )

    matches: Mapped[List["StoneMatch"]] = relationship(
        "StoneMatch", back_populates="stone", cascade="all, delete-orphan"
    )


class StoneMatch(Base):
    __tablename__ = "stone_matches"
    __table_args__ = (
        UniqueConstraint("stone_id", "post_id", name="uq_stone_post_match"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stone_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("stones.id", ondelete="CASCADE"), nullable=False
    )
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    match_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    alignment_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    stone: Mapped["Stone"] = relationship("Stone", back_populates="matches")
    post: Mapped["Post"] = relationship("Post", back_populates="stone_matches")


class Variant(Base):
    __tablename__ = "variants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    fl_label: Mapped[str] = mapped_column(Text, nullable=False)
    post_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    dictionary_size: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    avg_confidence: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    diacritical_set: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    script: Mapped[str] = mapped_column(Text, default="latin", server_default="latin")
