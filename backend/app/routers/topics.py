from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import Message
from ..schemas import TopicDetectRequest, TopicDetectResponse, Topic
from ..services import ollama

router = APIRouter()


@router.post("/detect", response_model=TopicDetectResponse)
async def detect_topics(req: TopicDetectRequest, db: AsyncSession = Depends(get_db)):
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

    raw_topics = await ollama.detect_topics(req.model, chat_text)

    topics = []
    for t in raw_topics:
        topics.append(Topic(
            title=t.get("title", "Untitled"),
            summary=t.get("summary", ""),
            speakers=t.get("speakers", []),
            message_count=t.get("message_count", 0),
        ))

    return TopicDetectResponse(topics=topics)
