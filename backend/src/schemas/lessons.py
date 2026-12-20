from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool, field_validator

from src.models.enums.lesson_materials import LessonMaterialStatus
from src.models.enums.transcripts import TranscriptionModel, TranscriptStatus


class ModelOptionSchema(BaseModel):
    id: TranscriptionModel
    title: str
    description: str


class RetryTranscriptionRequest(BaseModel):
    # Вариант для повторного запуска; если не указан, остаётся прежний у урока.
    model: TranscriptionModel | None = None


class LessonQuestionRequest(BaseModel):
    question: str


class LessonSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    topic: str | None = None
    transcription_model: TranscriptionModel
    created_at: datetime
    transcript_status: TranscriptStatus | None = None
    # False, если урок прислан пользователю: тогда это участник, а не автор.
    is_owner: bool = True


class ParticipantSchema(BaseModel):
    user_id: int
    name: str | None = None


class ContactSchema(BaseModel):
    """Тот, с кем можно поделиться уроком."""

    user_id: int
    name: str | None = None
    last_appointment_at: datetime


class AddParticipantRequest(BaseModel):
    user_id: int


class SegmentSchema(BaseModel):
    start: float
    end: float
    text: str
    speaker: str | None = None


class LessonSummaryPointSchema(BaseModel):
    text: str
    segment: int
    start: float
    end: float


class LessonSummaryJobSchema(BaseModel):
    id: UUID
    status: LessonMaterialStatus
    points: list[LessonSummaryPointSchema]
    completed_parts: int
    total_parts: int | None
    fallback_used: bool
    can_resume: bool
    error: str | None
    is_public: bool


class LessonSummaryPublicationRequest(BaseModel):
    is_public: StrictBool


class PublishedLessonSummarySchema(BaseModel):
    id: UUID
    creator_name: str | None
    is_own: bool
    points: list[LessonSummaryPointSchema]


class TranscriptSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lesson_id: UUID
    status: TranscriptStatus
    language: str | None = None
    segments: list[SegmentSchema] = []
    error: str | None = None
    note: str | None = None
    updated_at: datetime

    @field_validator("segments", mode="before")
    @classmethod
    def _no_segments_yet(cls, value):
        # До окончания распознавания в БД лежит NULL.
        return value or []
