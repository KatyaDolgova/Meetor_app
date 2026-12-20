from uuid import UUID

from sqlalchemy import select

from src.crud.impl.base import BaseDAO
from src.models.ai_chat import AIChat, AIChatExchange, AIChatSource


class AIChatDAO(BaseDAO):
    model = AIChat

    async def list_for_owner(self, owner_id: int):
        query = (
            select(AIChat)
            .where(AIChat.owner_id == owner_id)
            .order_by(AIChat.created_at.desc(), AIChat.id.desc())
        )
        return (await self.session.scalars(query)).all()

    async def list_sources(self, chat_id: UUID):
        query = (
            select(AIChatSource)
            .where(AIChatSource.chat_id == chat_id)
            .order_by(AIChatSource.created_at, AIChatSource.id)
        )
        return (await self.session.scalars(query)).all()

    async def list_exchanges(self, chat_id: UUID):
        query = (
            select(AIChatExchange)
            .where(AIChatExchange.chat_id == chat_id)
            .order_by(AIChatExchange.created_at, AIChatExchange.id)
        )
        return (await self.session.scalars(query)).all()
