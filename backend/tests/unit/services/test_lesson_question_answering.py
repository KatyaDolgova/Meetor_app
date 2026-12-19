import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from src.models.enums.transcripts import TranscriptStatus
from src.schemas.lessons import SegmentSchema, TranscriptSchema
from src.services.lesson.question_answering import answer_lesson_question
from src.services.llm.base import LLMResult
from tests.fake_llm import FakeLLMClient


@pytest.fixture
def transcript():
    return TranscriptSchema(
        lesson_id=uuid4(),
        status=TranscriptStatus.DONE,
        updated_at=datetime.now(UTC),
        segments=[
            SegmentSchema(start=0, end=5, text="Вводная реплика."),
            SegmentSchema(start=5, end=10, text="Говорим о конфедерациях."),
            SegmentSchema(start=10, end=15, text="Союз, сообщество, содружество."),
            SegmentSchema(start=15, end=20, text="Унитарное государство."),
            SegmentSchema(start=20, end=25, text="Федеративное государство."),
            SegmentSchema(start=25, end=30, text="Конец урока."),
        ],
    )


def _embed(texts):
    return [
        [1.0, 0.0] if "содружество" not in text and "Конец" not in text else [0.0, 1.0]
        for text in texts
    ]


def test_answer_uses_neighbor_and_original_timestamp(transcript):
    client = FakeLLMClient(
        [
            LLMResult(
                '{"answer":"Перечислены объединения.",'
                '"citations":[{"segment":3,"quote":"Союз, сообщество, содружество.",'
                '"start":99}]}',
                "fake",
            )
        ]
    )
    answer = answer_lesson_question(
        transcript, "Какие есть объединения?", _embed, client
    )

    assert answer.citations[0].start == 10
    assert answer.citations[0].end == 15
    context = json.loads(client.calls[0][1])["segments"]
    assert "3" in context
    assert "6" not in context


def test_answer_can_abstain(transcript):
    client = FakeLLMClient([LLMResult('{"answer":null,"citations":[]}', "fake")])

    answer = answer_lesson_question(
        transcript, "Когда принята Конституция?", _embed, client
    )

    assert answer.answer is None
    assert answer.citations == []


@pytest.mark.parametrize(
    ("segment", "quote"),
    [(3, "Выдуманная цитата"), (6, "Конец урока.")],
)
def test_answer_rejects_unsupported_citations(transcript, segment, quote):
    response = {"answer": "Ответ", "citations": [{"segment": segment, "quote": quote}]}
    client = FakeLLMClient([LLMResult(json.dumps(response), "fake")])

    with pytest.raises(ValueError, match="Цитата не найдена"):
        answer_lesson_question(transcript, "Что сказано?", _embed, client)
