import argparse
import asyncio
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from src.core.db.database import async_session_maker, engine
from src.core.exceptions import BaseError
from src.crud import Store
from src.schemas.lessons import TranscriptSchema
from src.services.embeddings import OllamaEmbeddings
from src.services.lesson.lesson_service import LessonService
from src.services.lesson.question_answering import (
    ModelLessonAnswer,
    answer_lesson_question,
)
from src.services.llm.base import LLMError
from src.services.llm.factory import get_llm_client


async def read_transcript(lesson_id: UUID, user_id: int) -> TranscriptSchema:
    try:
        async with async_session_maker() as session:
            service = LessonService(store=Store(session=session))
            return await service.get_transcript(user_id=user_id, lesson_id=lesson_id)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ищет фрагменты урока через Ollama и получает ответ выбранным способом."
    )
    parser.add_argument("lesson_id", type=UUID)
    parser.add_argument("user_id", type=int)
    parser.add_argument("question")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--embedding-model", default="bge-m3")
    parser.add_argument("--provider", choices=("groq", "ollama"), default="groq")
    args = parser.parse_args()

    try:
        transcript = asyncio.run(read_transcript(args.lesson_id, args.user_id))
        embed = OllamaEmbeddings(args.ollama_url, args.embedding_model)
        client = get_llm_client(
            ollama_url=args.ollama_url if args.provider == "ollama" else None,
            response_schema=ModelLessonAnswer.model_json_schema()
            if args.provider == "ollama"
            else None,
        )
        answer = answer_lesson_question(transcript, args.question, embed, client)
    except BaseError as exc:
        parser.exit(1, f"{exc.detail}\n")
    except SQLAlchemyError:
        parser.exit(1, "Не удалось прочитать транскрипт из базы данных.\n")
    except (ValueError, LLMError) as exc:
        parser.exit(1, f"{exc}\n")
    print(answer.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
