"""
One-time migration script: classify existing posts with detected_variant
and has_citations, then remove TokenOccurrence rows for non-Ladd posts.

Usage:
    cd backend
    python -m seeds.migrate_variant_detection
"""
import asyncio
import sys

from sqlalchemy import select, delete, func, update
from sqlalchemy.orm import selectinload

from app.database import engine as async_engine, async_session_factory, Base
from app.models.models import Post, PostSection, TokenOccurrence
from app.services.ingestion import detect_script_variant, has_citation_patterns


async def migrate():
    # Ensure columns exist
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as db:
        # Get all posts with their sections
        result = await db.execute(
            select(Post).options(selectinload(Post.sections))
        )
        posts = result.scalars().all()

        print(f"Processing {len(posts)} posts...")

        non_ladd_ids = []
        citation_count = 0
        variant_counts = {}

        for post in posts:
            # Build conlang text from sections
            conlang_text = " ".join(
                s.raw_text for s in post.sections
                if s.section_type == "conlang"
            )

            # Detect script variant
            script_variant = detect_script_variant(conlang_text)
            post.detected_variant = script_variant

            # Detect citations
            sections_data = [
                {"section_type": s.section_type, "raw_text": s.raw_text}
                for s in post.sections
            ]
            citations = has_citation_patterns(sections_data)
            post.has_citations = 1 if citations else 0

            variant_counts[script_variant] = variant_counts.get(script_variant, 0) + 1

            if citations:
                citation_count += 1

            if script_variant != "ladd":
                non_ladd_ids.append(post.id)
                print(f"  Post {post.id}: '{post.title[:60] if post.title else 'Untitled'}' -> {script_variant}")

        # Remove token occurrences for non-Ladd posts
        if non_ladd_ids:
            token_count_result = await db.execute(
                select(func.count(TokenOccurrence.id)).where(
                    TokenOccurrence.post_id.in_(non_ladd_ids)
                )
            )
            tokens_to_remove = token_count_result.scalar() or 0

            await db.execute(
                delete(TokenOccurrence).where(
                    TokenOccurrence.post_id.in_(non_ladd_ids)
                )
            )
            print(f"\nRemoved {tokens_to_remove} token occurrences from {len(non_ladd_ids)} non-Ladd posts")

        await db.commit()

        print(f"\nSummary:")
        print(f"  Total posts: {len(posts)}")
        for variant, count in sorted(variant_counts.items()):
            print(f"  {variant}: {count} posts")
        print(f"  Posts with citations: {citation_count}")
        print(f"  Non-Ladd posts (tokens removed): {len(non_ladd_ids)}")


if __name__ == "__main__":
    asyncio.run(migrate())
