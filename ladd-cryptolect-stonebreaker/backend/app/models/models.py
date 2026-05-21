from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Text, Float, DateTime, Date,
    ForeignKey, UniqueConstraint, CheckConstraint, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base


class Post(Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(Text, unique=True, nullable=False)
    title = Column(Text)
    date = Column(Date)
    author = Column(Text)
    labels = Column(JSON, default=list)
    raw_html = Column(Text)
    parsed_at = Column(DateTime)

    sections = relationship("PostSection", back_populates="post", cascade="all, delete-orphan")
    token_occurrences = relationship("TokenOccurrence", back_populates="post", cascade="all, delete-orphan")
    dictionary_sources = relationship("DictionarySource", back_populates="post")
    stone = relationship("Stone", back_populates="post", uselist=False)


class PostSection(Base):
    __tablename__ = "post_sections"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=False)
    section_order = Column(Integer, nullable=False)
    section_type = Column(Text, nullable=False)
    raw_text = Column(Text, nullable=False)
    decoded_text = Column(Text)
    confidence = Column(Float)
    notes = Column(Text)

    __table_args__ = (
        CheckConstraint(
            "section_type IN ('english', 'conlang', 'anchor', 'bibliography', 'image')",
            name="ck_section_type"
        ),
    )

    post = relationship("Post", back_populates="sections")
    token_occurrences = relationship("TokenOccurrence", back_populates="section", cascade="all, delete-orphan")


class Dictionary(Base):
    __tablename__ = "dictionary"

    id = Column(Integer, primary_key=True, index=True)
    variant = Column(Text, nullable=False, default="ladd")
    conlang = Column(Text, nullable=False)
    english = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False, default=0.5)
    signal = Column(Text, nullable=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("variant", "conlang", "english", name="uq_variant_conlang_english"),
        CheckConstraint(
            "signal IN ('function', 'grammar', 'context', 'domain', 'pattern', 'stone')",
            name="ck_signal_type"
        ),
    )

    sources = relationship("DictionarySource", back_populates="dictionary_entry", cascade="all, delete-orphan")


class DictionarySource(Base):
    __tablename__ = "dictionary_sources"

    id = Column(Integer, primary_key=True, index=True)
    dictionary_id = Column(Integer, ForeignKey("dictionary.id"), nullable=False)
    post_id = Column(Integer, ForeignKey("posts.id"))
    context = Column(Text)
    added_at = Column(DateTime, default=datetime.utcnow)

    dictionary_entry = relationship("Dictionary", back_populates="sources")
    post = relationship("Post", back_populates="dictionary_sources")


class TokenOccurrence(Base):
    __tablename__ = "token_occurrences"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(Text, nullable=False, index=True)
    variant = Column(Text, nullable=False, default="ladd")
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=False)
    section_id = Column(Integer, ForeignKey("post_sections.id"), nullable=False)
    position = Column(Integer, nullable=False)
    context = Column(Text)

    post = relationship("Post", back_populates="token_occurrences")
    section = relationship("PostSection", back_populates="token_occurrences")


class Stone(Base):
    __tablename__ = "stones"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(Text, nullable=False)
    author = Column(Text)
    year = Column(Integer)
    match_confidence = Column(Float)
    post_id = Column(Integer, ForeignKey("posts.id"))
    notes = Column(Text)

    post = relationship("Post", back_populates="stone")
