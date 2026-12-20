from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints


class CreateAIChatRequest(BaseModel):
    lesson_id: UUID
    title: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
        ]
        | None
    ) = None


class AIChatSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime


class AIChatSourceSchema(BaseModel):
    id: UUID
    lesson_id: UUID | None
    title: str
    is_available: bool


class AIChatCitationSchema(BaseModel):
    segment: int
    quote: str
    start: float
    end: float


class AIChatExchangeSchema(BaseModel):
    id: UUID
    question: str
    answer: str | None
    model: str
    source_id: UUID | None
    source_title: str
    lesson_id: UUID | None
    transcript_version: str
    citations: list[AIChatCitationSchema]
    created_at: datetime


class AIChatDetailSchema(AIChatSchema):
    sources: list[AIChatSourceSchema]
    history: list[AIChatExchangeSchema]
