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
    force: bool = False  # if False, return cached summary when available


class Topic(BaseModel):
    title: str
    summary: str
    speakers: list[str]
    message_count: int


class TopicDetectResponse(BaseModel):
    topics: list[Topic]
    summary: str = ""
    title: str = ""
    cached: bool = False
    summary_id: int | None = None


class ChatSummaryResponse(BaseModel):
    id: int
    chat_id: int
    dates: list[str]
    title: str
    summary: str
    topics: list[Topic]
    created_at: datetime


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
    creation_method: str = "quick"
    creation_method_label: str = "Quick create"
    optimizer: str | None = None
    optimizer_label: str | None = None


class VoiceProfileDetail(VoiceProfileResponse):
    creation_params: dict[str, dict[str, Any]] = Field(default_factory=dict)
    synthesis_params: dict[str, dict[str, Any]] = Field(default_factory=dict)


class VoiceProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    tags: list[str] | None = None
    preview_language: str | None = None
    creation_params: dict[str, dict[str, Any]] | None = None
    synthesis_params: dict[str, dict[str, Any]] | None = None


class OptimizeRequest(BaseModel):
    voice_id: int
    strategy: str = "tpe"
    iterations: int = 60
    patience: int = 0
    time_budget: float | None = None
    samples_per_trial: int = 2
    seed: int = 1234
    weights: dict[str, float] | None = None
    enabled: dict[str, bool] | None = None
    eval_text: str | None = None
    eval_mode: str = "match_target"  # "match_target" auto-transcribes the held-out slice
    asr_size: str = "small"
    language: str = "en"
    holdout_frac: float = 0.3
    space: dict[str, dict[str, Any]] | None = None
    preview_language: str | None = None


class FinetuneRequest(BaseModel):
    voice_id: int
    epochs: int = 6
    batch_size: int = 3
    grad_accum: int = 8
    learning_rate: float = 5e-6
    language: str = "en"


class OllamaModel(BaseModel):
    name: str
    size: str
    modified_at: str


class ModelListResponse(BaseModel):
    ollama_models: list[OllamaModel]
    tts_engines: list[str]
