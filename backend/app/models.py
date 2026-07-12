from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class Chat(Base):
    __tablename__ = "chats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    uploaded_at = Column(DateTime, nullable=False)
    total_messages = Column(Integer, default=0)

    messages = relationship("Message", back_populates="chat", cascade="all, delete-orphan")
    summaries = relationship("ChatSummary", back_populates="chat", cascade="all, delete-orphan")


class ChatSummary(Base):
    """Persisted LLM summary for a chat over one or more date keys."""

    __tablename__ = "chat_summaries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(Integer, ForeignKey("chats.id"), nullable=False, index=True)
    dates = Column(String(512), nullable=False)  # comma-sorted date keys
    title = Column(String(512), nullable=False, default="")
    summary = Column(Text, nullable=False, default="")
    topics_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime, nullable=False)

    chat = relationship("Chat", back_populates="summaries")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(Integer, ForeignKey("chats.id"), nullable=False)
    timestamp = Column(DateTime, nullable=False)
    date_key = Column(String(10), nullable=False, index=True)
    speaker = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)

    chat = relationship("Chat", back_populates="messages")


class VoiceProfile(Base):
    __tablename__ = "voice_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)
    engine = Column(String(50), nullable=False)
    sample_path = Column(String(512), nullable=False)
    created_at = Column(DateTime, nullable=False)


class GeneratedAudio(Base):
    __tablename__ = "generated_audio"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(Integer, ForeignKey("chats.id"), nullable=False)
    title = Column(String(512), nullable=False)
    dates = Column(Text, nullable=False)
    topics = Column(Text, nullable=False)
    file_path = Column(String(512), nullable=False)
    created_at = Column(DateTime, nullable=False)
