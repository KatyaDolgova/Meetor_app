from uuid import UUID

from fastapi import APIRouter, Depends, status

from src.core.db.redis_cache import RedisCache, get_cache
from src.core.dependencies import get_any_user_id
from src.schemas.ai_chat import (
    AIChatDetailSchema,
    AIChatExchangeSchema,
    AIChatSchema,
    CreateAIChatRequest,
)
from src.schemas.lessons import LessonQuestionRequest
from src.services.ai_chat import AIChatService

router = APIRouter(tags=["AI chats"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_ai_chat(
    request: CreateAIChatRequest,
    user_id: int = Depends(get_any_user_id),
    service: AIChatService = Depends(),
) -> AIChatDetailSchema:
    return await service.create(user_id, request.lesson_id, request.title)


@router.get("")
async def list_ai_chats(
    user_id: int = Depends(get_any_user_id),
    service: AIChatService = Depends(),
) -> list[AIChatSchema]:
    return await service.list_chats(user_id)


@router.get("/{chat_id}")
async def get_ai_chat(
    chat_id: UUID,
    user_id: int = Depends(get_any_user_id),
    service: AIChatService = Depends(),
) -> AIChatDetailSchema:
    return await service.get_chat(user_id, chat_id)


@router.post("/{chat_id}/questions", status_code=status.HTTP_201_CREATED)
async def ask_ai_chat(
    chat_id: UUID,
    request: LessonQuestionRequest,
    user_id: int = Depends(get_any_user_id),
    service: AIChatService = Depends(),
    cache: RedisCache | None = Depends(get_cache),
) -> AIChatExchangeSchema:
    return await service.ask(user_id, chat_id, request.question, cache)
