import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import Message, ChatSummary, Chat
from ..schemas import (
    TopicDetectRequest,
    TopicDetectResponse,
    Topic,
    ChatSummaryResponse,
)
from ..services import ollama

router = APIRouter()


def _dates_key(dates: list[str]) -> str:
    return ",".join(sorted(dates))


def _parse_topics(topics_json: str) -> list[Topic]:
    try:
        raw = json.loads(topics_json or "[]")
    except json.JSONDecodeError:
        return []
    topics = []
    for t in raw:
        if not isinstance(t, dict):
            continue
        topics.append(
            Topic(
                title=t.get("title", "Untitled"),
                summary=t.get("summary", ""),
                speakers=t.get("speakers", []) or [],
                message_count=int(t.get("message_count", 0) or 0),
            )
        )
    return topics


def _topics_to_dicts(topics: list[Topic]) -> list[dict]:
    return [
        {
            "title": t.title,
            "summary": t.summary,
            "speakers": t.speakers,
            "message_count": t.message_count,
        }
        for t in topics
    ]


def _summary_to_response(row: ChatSummary) -> ChatSummaryResponse:
    return ChatSummaryResponse(
        id=row.id,
        chat_id=row.chat_id,
        dates=[d for d in (row.dates or "").split(",") if d],
        title=row.title or "",
        summary=row.summary or "",
        topics=_parse_topics(row.topics_json),
        created_at=row.created_at,
    )


def _compose_overview(topics: list[Topic]) -> tuple[str, str]:
    """Build a single title + combined paragraph from topic list."""
    if not topics:
        return "Discussion summary", ""
    title = topics[0].title if len(topics) == 1 else "Discussion overview"
    parts = []
    for t in topics:
        body = (t.summary or "").strip()
        if not body:
            continue
        if len(topics) == 1:
            parts.append(body)
        else:
            parts.append(f"{t.title}: {body}")
    return title, "\n\n".join(parts)


def _is_failed_summary(row: ChatSummary) -> bool:
    text = (row.summary or "").strip()
    if text == "Unable to produce a summary for this chat.":
        return True
    topics = _parse_topics(row.topics_json)
    if not topics:
        return True
    return all(
        (t.summary or "").strip() in ("", "Unable to produce a summary for this chat.")
        for t in topics
    )


@router.get("/summaries/{chat_id}", response_model=list[ChatSummaryResponse])
async def list_summaries(chat_id: int, db: AsyncSession = Depends(get_db)):
    chat_exists = await db.execute(select(Chat.id).where(Chat.id == chat_id))
    if chat_exists.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Chat not found")

    result = await db.execute(
        select(ChatSummary)
        .where(ChatSummary.chat_id == chat_id)
        .order_by(ChatSummary.created_at.desc())
    )
    rows = result.scalars().all()

    # Drop placeholder failures left by older builds
    usable = []
    for row in rows:
        if _is_failed_summary(row):
            await db.delete(row)
            continue
        usable.append(row)
    if len(usable) != len(rows):
        await db.commit()

    return [_summary_to_response(r) for r in usable]


@router.post("/detect", response_model=TopicDetectResponse)
async def detect_topics(req: TopicDetectRequest, db: AsyncSession = Depends(get_db)):
    if not req.dates:
        raise HTTPException(status_code=400, detail="Select at least one date")

    dates_key = _dates_key(req.dates)

    if not req.force:
        cached = await db.execute(
            select(ChatSummary).where(
                ChatSummary.chat_id == req.chat_id,
                ChatSummary.dates == dates_key,
            )
        )
        existing = cached.scalar_one_or_none()
        if existing:
            topics = _parse_topics(existing.topics_json)
            return TopicDetectResponse(
                topics=topics,
                summary=existing.summary or "",
                title=existing.title or "",
                cached=True,
                summary_id=existing.id,
            )

    query = (
        select(Message)
        .where(Message.chat_id == req.chat_id)
        .where(Message.date_key.in_(req.dates))
        .order_by(Message.timestamp)
    )
    result = await db.execute(query)
    messages = result.scalars().all()

    if not messages:
        raise HTTPException(status_code=404, detail="No messages found for the selected dates")

    chat_text = "\n".join(
        f"[{m.timestamp.strftime('%H:%M')}] {m.speaker}: {m.content}"
        for m in messages
    )

    MAX_CHARS = 12000
    if len(chat_text) > MAX_CHARS:
        chat_text = chat_text[:MAX_CHARS] + "\n... (truncated)"

    try:
        raw_topics = await ollama.detect_topics(req.model, chat_text)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Topic detection failed: {exc}",
        ) from exc

    topics: list[Topic] = []
    for t in raw_topics:
        speakers = t.get("speakers", []) or []
        if not isinstance(speakers, list):
            speakers = []
        summary = str(t.get("summary") or "").strip()
        if not summary or summary == "Unable to produce a summary for this chat.":
            continue
        topics.append(
            Topic(
                title=t.get("title", "Untitled"),
                summary=summary,
                speakers=[str(s) for s in speakers],
                message_count=int(t.get("message_count", 0) or 0),
            )
        )

    if not topics:
        raise HTTPException(
            status_code=502,
            detail="Topic detection returned no usable summary. Try again or switch models.",
        )

    title, overview = _compose_overview(topics)

    existing_q = await db.execute(
        select(ChatSummary).where(
            ChatSummary.chat_id == req.chat_id,
            ChatSummary.dates == dates_key,
        )
    )
    existing = existing_q.scalar_one_or_none()
    if existing:
        existing.title = title
        existing.summary = overview
        existing.topics_json = json.dumps(_topics_to_dicts(topics))
        existing.created_at = datetime.utcnow()
        row = existing
    else:
        row = ChatSummary(
            chat_id=req.chat_id,
            dates=dates_key,
            title=title,
            summary=overview,
            topics_json=json.dumps(_topics_to_dicts(topics)),
            created_at=datetime.utcnow(),
        )
        db.add(row)

    await db.commit()
    await db.refresh(row)

    return TopicDetectResponse(
        topics=topics,
        summary=overview,
        title=title,
        cached=False,
        summary_id=row.id,
    )
