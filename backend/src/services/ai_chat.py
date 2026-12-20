from datetime import UTC, datetime
from uuid import UUID

from fastapi import Depends, HTTPException, status

from src.core.db.redis_cache import RedisCache
from src.core.dependencies import get_store
from src.core.exceptions import LessonNotFoundError, NotFoundException
from src.crud import Store
from src.models.ai_chat import AIChat, AIChatExchange, AIChatSource
from src.models.enums.transcripts import TranscriptStatus
from src.schemas.ai_chat import (
    AIChatDetailSchema,
    AIChatExchangeSchema,
    AIChatSchema,
    AIChatSourceSchema,
)
from src.schemas.lessons import TranscriptSchema
from src.services.lesson.lesson_service import LessonService


class AIChatService:
    def __init__(self, store: Store = Depends(get_store)) -> None:
        self._store = store
        self._lessons = LessonService(store)

    async def create(
        self, user_id: int, lesson_id: UUID, title: str | None
    ) -> AIChatDetailSchema:
        lesson = await self._lessons.get_lesson(user_id, lesson_id)
        chat = await self._store.ai_chat.add(
            owner_id=user_id, title=title or lesson.title
        )
        source = AIChatSource(chat_id=chat.id, lesson_id=lesson_id, title=lesson.title)
        self._store.session.add(source)
        await self._store.session.flush()
        return AIChatDetailSchema(
            **AIChatSchema.model_validate(chat).model_dump(),
            sources=[
                self._source_schema(
                    source, lesson.transcript_status == TranscriptStatus.DONE
                )
            ],
            history=[],
        )

    async def list_chats(self, user_id: int) -> list[AIChatSchema]:
        return [
            AIChatSchema.model_validate(chat)
            for chat in await self._store.ai_chat.list_for_owner(user_id)
        ]

    async def get_chat(self, user_id: int, chat_id: UUID) -> AIChatDetailSchema:
        chat = await self._owned_chat(user_id, chat_id)
        sources = await self._store.ai_chat.list_sources(chat_id)
        available = {}
        for source in sources:
            transcript = await self._ready_transcript(user_id, source)
            if transcript is not None:
                available[source.id] = transcript

        return AIChatDetailSchema(
            **AIChatSchema.model_validate(chat).model_dump(),
            sources=[
                self._source_schema(source, source.id in available)
                for source in sources
            ],
            history=[
                self._exchange_schema(exchange, available.get(exchange.source_id))
                for exchange in await self._store.ai_chat.list_exchanges(chat_id)
            ],
        )

    async def ask(
        self, user_id: int, chat_id: UUID, question: str, cache: RedisCache | None
    ) -> AIChatExchangeSchema:
        await self._owned_chat(user_id, chat_id)
        sources = await self._store.ai_chat.list_sources(chat_id)
        source = sources[0] if sources else None
        transcript = await self._ready_transcript(user_id, source) if source else None
        if transcript is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "В чате нет доступной готовой расшифровки."
            )

        result = await self._lessons.answer_transcript_question(
            user_id, transcript, question, cache
        )
        current = await self._ready_transcript(user_id, source)
        if current is None or current.updated_at != transcript.updated_at:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Расшифровка изменилась или стала недоступна."
            )

        exchange = AIChatExchange(
            chat_id=chat_id,
            source_id=source.id,
            source_title=source.title,
            transcript_version=transcript.updated_at.isoformat(),
            question=question.strip(),
            answer=result.answer,
            model_name=result.model,
            citations=[citation.model_dump() for citation in result.citations],
            created_at=datetime.now(UTC),
        )
        self._store.session.add(exchange)
        await self._store.session.flush()
        return self._exchange_schema(exchange, current)

    async def _owned_chat(self, user_id: int, chat_id: UUID) -> AIChat:
        chat = await self._store.ai_chat.find_one_or_none(id=chat_id, owner_id=user_id)
        if chat is None:
            raise NotFoundException("ИИ-чат не найден.")
        return chat

    async def _ready_transcript(
        self, user_id: int, source: AIChatSource
    ) -> TranscriptSchema | None:
        if source.lesson_id is None:
            return None
        try:
            transcript = await self._lessons.get_transcript(user_id, source.lesson_id)
        except (LessonNotFoundError, NotFoundException):
            return None
        return transcript if transcript.status == TranscriptStatus.DONE else None

    @staticmethod
    def _source_schema(source: AIChatSource, available: bool) -> AIChatSourceSchema:
        return AIChatSourceSchema(
            id=source.id,
            lesson_id=source.lesson_id if available else None,
            title=source.title,
            is_available=available,
        )

    @staticmethod
    def _exchange_schema(
        exchange: AIChatExchange, transcript: TranscriptSchema | None
    ) -> AIChatExchangeSchema:
        created_at = exchange.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        return AIChatExchangeSchema(
            id=exchange.id,
            question=exchange.question,
            answer=exchange.answer,
            model=exchange.model_name,
            source_id=exchange.source_id,
            source_title=exchange.source_title,
            lesson_id=(
                transcript.lesson_id
                if transcript
                and transcript.updated_at.isoformat() == exchange.transcript_version
                else None
            ),
            transcript_version=exchange.transcript_version,
            citations=exchange.citations,
            created_at=created_at,
        )
