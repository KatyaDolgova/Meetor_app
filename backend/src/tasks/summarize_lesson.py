import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from src.config import settings
from src.core.exceptions import BaseError
from src.crud import Store
from src.models.enums.lesson_materials import LessonMaterialStatus
from src.models.enums.transcripts import TranscriptStatus
from src.models.lesson_material import LessonMaterial
from src.schemas.lessons import TranscriptSchema
from src.services.llm.base import LLMError, LLMResult
from src.services.llm.factory import get_llm_client
from src.tasks.celery_app import celery_app


async def _read_source(store: Store, material: LessonMaterial) -> TranscriptSchema:
    # The lesson service imports transcription tasks during initialization.
    from src.services.lesson.lesson_service import LessonService

    return await LessonService(store=store).get_transcript(
        user_id=material.creator_id, lesson_id=material.lesson_id
    )


def _check_source(transcript: TranscriptSchema, captured_version: str) -> None:
    if (
        transcript.status != TranscriptStatus.DONE
        or transcript.updated_at.isoformat() != captured_version
    ):
        raise ValueError("Транскрипт изменился. Создайте новый конспект.")


@asynccontextmanager
async def _store(session_maker: sessionmaker) -> AsyncIterator[Store]:
    async with session_maker() as session:
        yield Store(session=session)
        await session.commit()


async def _process(session_maker: sessionmaker, material_id: UUID) -> None:
    from src.services.lesson.chunking import chunk_passages
    from src.services.lesson.summary import (
        MAX_DEMO_REQUEST_CHARS,
        SUMMARY_INSTRUCTION,
        ShortLessonSummary,
        assemble_summary,
        summarize_passages,
        summary_segments,
    )

    async with _store(session_maker) as store:
        material = await store.lesson_material.claim_pending_summary(material_id)
    if material is None:
        return

    progress = dict(material.generation_progress or {})
    try:
        async with _store(session_maker) as store:
            transcript = await _read_source(store, material)
        version = progress.get(
            "transcript_updated_at", transcript.updated_at.isoformat()
        )
        _check_source(transcript, version)
        segments = summary_segments(transcript)
        chunks = chunk_passages(
            ((number, segment.text) for number, segment in segments.items()),
            MAX_DEMO_REQUEST_CHARS - len(SUMMARY_INSTRUCTION),
        )
        if progress.get("total_parts", len(chunks)) != len(chunks):
            raise ValueError(
                "Разбиение транскрипта изменилось. Создайте новый конспект."
            )
        completed = list(progress.get("completed_parts", []))
        progress.update(
            transcript_updated_at=version,
            total_parts=len(chunks),
            completed_parts=completed,
            pause_reason=None,
        )
        async with _store(session_maker) as store:
            await store.lesson_material.update(
                material_id, generation_progress=progress
            )

        client = get_llm_client()
        backup = settings.LLM_FALLBACK_MODEL

        def generate(instruction: str, text: str) -> LLMResult:
            nonlocal client, backup
            try:
                return client.generate(instruction, text)
            except LLMError as exc:
                if exc.status_code != 429 or not backup or backup == settings.LLM_MODEL:
                    raise
                client = get_llm_client(model=backup)
                backup = None
                return client.generate(instruction, text)

        saved_indices = {part["index"] for part in completed}
        for index, chunk in enumerate(chunks):
            if index in saved_indices:
                continue
            async with _store(session_maker) as store:
                _check_source(await _read_source(store, material), version)
            part = await asyncio.to_thread(
                summarize_passages, chunk, segments, generate
            )
            async with _store(session_maker) as store:
                _check_source(await _read_source(store, material), version)
                completed.append({"index": index, **part.model_dump(mode="json")})
                await store.lesson_material.update(
                    material_id, generation_progress=progress
                )

        async with _store(session_maker) as store:
            _check_source(await _read_source(store, material), version)
        parts = [
            ShortLessonSummary.model_validate(part)
            for part in sorted(completed, key=lambda part: part["index"])
        ]
        summary = await asyncio.to_thread(assemble_summary, parts, segments, generate)
        async with _store(session_maker) as store:
            _check_source(await _read_source(store, material), version)
            await store.lesson_material.update(
                material_id,
                status=LessonMaterialStatus.DONE,
                content=summary.model_dump(mode="json"),
                model_name=summary.model,
                generation_progress=progress,
            )
    except (BaseError, LLMError, ValueError) as exc:
        limited = isinstance(exc, LLMError) and exc.status_code == 429
        if progress:
            progress["pause_reason"] = "rate_limit" if limited else "error"
        async with _store(session_maker) as store:
            await store.lesson_material.update(
                material_id,
                status=LessonMaterialStatus.FAILED,
                error="Лимит Groq исчерпан." if limited else str(exc),
                generation_progress=progress or None,
            )


async def _run(material_id: UUID) -> None:
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    try:
        await _process(session_maker, material_id)
    finally:
        await engine.dispose()


@celery_app.task(name="tasks.summarize_lesson", queue="lesson_summaries")
def summarize_lesson_task(material_id: str) -> None:
    asyncio.run(_run(UUID(material_id)))
