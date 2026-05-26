from pydantic import BaseModel, Field
from datetime import datetime
from typing import Any


class DateSummary(BaseModel):
    date: str
    message_count: int
    contributors: list[dict]


class ChatUploadResponse(BaseModel):
    chat_id: int
    filename: str
    total_messages: int
    dates: list[DateSummary]


class TopicDetectRequest(BaseModel):
    chat_id: int
    dates: list[str]
    model: str = "llama3.1"


class Topic(BaseModel):
    title: str
    summary: str
    speakers: list[str]
    message_count: int


class TopicDetectResponse(BaseModel):
    topics: list[Topic]


class GenerateRequest(BaseModel):
    chat_id: int
    dates: list[str]
    topics: list[str]
    llm_model: str = "llama3.1"
    tts_engine: str = "xtts"
    speaker_voice_map: dict[str, int] | None = Field(
        default=None,
        description="Maps chat speaker name to voice profile id (explicit assignments from Generate tab).",
    )


class GenerateResponse(BaseModel):
    audio_id: int
    audio_url: str
    title: str
    duration_seconds: float


class VoiceProfileCreate(BaseModel):
    name: str
    engine: str = "xtts"


class VoiceProfileResponse(BaseModel):
    id: int
    name: str
    engine: str
    sample_path: str
    created_at: datetime
    preview_audio_url: str | None = None
    tags: list[str] = Field(default_factory=list)
    preview_language: str = "en"


class VoiceProfileDetail(VoiceProfileResponse):
    creation_params: dict[str, dict[str, Any]] = Field(default_factory=dict)
    synthesis_params: dict[str, dict[str, Any]] = Field(default_factory=dict)


class VoiceProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    tags: list[str] | None = None
    preview_language: str | None = None
    creation_params: dict[str, dict[str, Any]] | None = None
    synthesis_params: dict[str, dict[str, Any]] | None = None


class OllamaModel(BaseModel):
    name: str
    size: str
    modified_at: str


class ModelListResponse(BaseModel):
    ollama_models: list[OllamaModel]
    tts_engines: list[str]
