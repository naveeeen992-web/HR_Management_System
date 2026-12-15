"""Module 9 Service: PostgreSQL GIN Full-Text Wiki Search & Revision Diff Engine."""

from __future__ import annotations

import difflib
from typing import Any

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.kb.models import WikiPage, WikiRevision


async def search_wiki_pages(db: AsyncSession, q: str | None = None) -> list[WikiPage]:
    """Search wiki pages using PostgreSQL tsvector/GIN index or portable SQLite ILIKE."""
    cleaned = (q or "").strip()
    if not cleaned:
        return list((await db.scalars(select(WikiPage))).all())

    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect == "postgresql":
        rows = (
            await db.scalars(
                select(WikiPage).where(
                    text(
                        "to_tsvector('english', coalesce(title,'') || ' ' || coalesce(section,'') || ' ' || "
                        "coalesce(body,'') || ' ' || coalesce(code_snippet,'')) @@ plainto_tsquery('english', :q)"
                    ).bindparams(q=cleaned)
                )
            )
        ).all()
        if rows:
            return list(rows)

    pattern = f"%{cleaned}%"
    return list(
        (
            await db.scalars(
                select(WikiPage).where(
                    or_(
                        WikiPage.title.ilike(pattern),
                        WikiPage.section.ilike(pattern),
                        WikiPage.body.ilike(pattern),
                        WikiPage.code_snippet.ilike(pattern),
                    )
                )
            )
        ).all()
    )


def build_revision_diff(rev_from: WikiRevision, rev_to: WikiRevision) -> dict[str, Any]:
    """Generate unified + structured line-by-line diff between two WikiRevision snapshots."""
    from_text = f"# {rev_from.title}\n\n{rev_from.body}\n\n```\n{rev_from.code_snippet}\n```"
    to_text = f"# {rev_to.title}\n\n{rev_to.body}\n\n```\n{rev_to.code_snippet}\n```"

    from_lines = from_text.splitlines()
    to_lines = to_text.splitlines()
    unified = list(
        difflib.unified_diff(
            from_lines,
            to_lines,
            fromfile=f"v{rev_from.version_num}",
            tofile=f"v{rev_to.version_num}",
            lineterm="",
        )
    )
    structured_lines = []
    for line in unified:
        if line.startswith(("---", "+++", "@@")):
            structured_lines.append({"kind": "meta", "text": line})
        elif line.startswith("+"):
            structured_lines.append({"kind": "add", "text": line[1:]})
        elif line.startswith("-"):
            structured_lines.append({"kind": "del", "text": line[1:]})
        else:
            structured_lines.append({"kind": "ctx", "text": line[1:] if line.startswith(" ") else line})

    return {
        "from_version": rev_from.version_num,
        "to_version": rev_to.version_num,
        "edited_by": rev_to.edited_by,
        "change_summary": rev_to.change_summary,
        "unified_diff": "\n".join(unified),
        "lines": structured_lines,
    }
