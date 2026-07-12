from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..database import get_db
from ..models import Chat, Message
from ..parser import parse_whatsapp_chat, get_date_summaries
from ..schemas import ChatUploadResponse, DateSummary

router = APIRouter()


@router.post("/upload", response_model=ChatUploadResponse)
async def upload_chat(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    if not file.filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="Only .txt files are supported")

    content = await file.read()
    text = content.decode("utf-8", errors="ignore")
    parsed = parse_whatsapp_chat(text)

    if not parsed:
        raise HTTPException(status_code=400, detail="No messages found. Check the chat export format.")

    chat = Chat(
        filename=file.filename,
        uploaded_at=datetime.utcnow(),
        total_messages=len(parsed),
    )
    db.add(chat)
    await db.flush()

    db_messages = [
        Message(
            chat_id=chat.id,
            timestamp=msg.timestamp,
            date_key=msg.date_key,
            speaker=msg.speaker,
            content=msg.content,
        )
        for msg in parsed
    ]
    db.add_all(db_messages)
    await db.commit()

    summaries = get_date_summaries(parsed)

    return ChatUploadResponse(
        chat_id=chat.id,
        filename=file.filename,
        total_messages=len(parsed),
        dates=[DateSummary(**s) for s in summaries],
    )


@router.get("/")
async def list_chats(db: AsyncSession = Depends(get_db)):
    from ..models import ChatSummary
    from sqlalchemy import func

    result = await db.execute(select(Chat).order_by(Chat.uploaded_at.desc()))
    chats = result.scalars().all()

    summary_counts = await db.execute(
        select(ChatSummary.chat_id, func.count(ChatSummary.id)).group_by(ChatSummary.chat_id)
    )
    count_map = {chat_id: n for chat_id, n in summary_counts.all()}

    return [
        {
            "id": c.id,
            "filename": c.filename,
            "uploaded_at": c.uploaded_at.isoformat(),
            "total_messages": c.total_messages,
            "has_summary": count_map.get(c.id, 0) > 0,
            "summary_count": count_map.get(c.id, 0),
        }
        for c in chats
    ]


@router.get("/{chat_id}/dates")
async def get_dates(chat_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Message).where(Message.chat_id == chat_id).order_by(Message.timestamp)
    )
    messages = result.scalars().all()

    if not messages:
        raise HTTPException(status_code=404, detail="Chat not found")

    from collections import Counter, defaultdict

    by_date = defaultdict(list)
    for m in messages:
        by_date[m.date_key].append(m)

    summaries = []
    for date_key in sorted(by_date.keys()):
        day_msgs = by_date[date_key]
        speaker_counts = Counter(m.speaker for m in day_msgs)
        summaries.append({
            "date": date_key,
            "message_count": len(day_msgs),
            "contributors": [
                {"name": name, "count": count}
                for name, count in speaker_counts.most_common(5)
            ],
        })

    return summaries


@router.get("/{chat_id}/speakers")
async def get_chat_speakers(
    chat_id: int,
    dates: list[str] | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Distinct speaker names for this chat; optionally restricted to selected dates."""
    chat_exists = await db.execute(select(Chat.id).where(Chat.id == chat_id))
    if chat_exists.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Chat not found")

    stmt = select(Message.speaker).where(Message.chat_id == chat_id)
    if dates:
        stmt = stmt.where(Message.date_key.in_(dates))
    stmt = stmt.distinct().order_by(Message.speaker)
    result = await db.execute(stmt)
    names = [row[0] for row in result.all() if row[0]]
    return {"speakers": names}


@router.get("/{chat_id}/messages")
async def get_messages(chat_id: int, date: str | None = None, db: AsyncSession = Depends(get_db)):
    query = select(Message).where(Message.chat_id == chat_id)
    if date:
        query = query.where(Message.date_key == date)
    query = query.order_by(Message.timestamp)

    result = await db.execute(query)
    messages = result.scalars().all()

    return [
        {
            "id": m.id,
            "timestamp": m.timestamp.isoformat(),
            "speaker": m.speaker,
            "content": m.content,
        }
        for m in messages
    ]


@router.delete("/{chat_id}")
async def delete_chat(chat_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Chat).where(Chat.id == chat_id))
    chat = result.scalar_one_or_none()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    await db.delete(chat)
    await db.commit()
    return {"status": "deleted"}
