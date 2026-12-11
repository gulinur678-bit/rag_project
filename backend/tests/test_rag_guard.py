import pytest

from app.services import rag as rag_module
from app.services.llm import REFUSAL_MESSAGE, LLMAnswer
from app.services.retrieval import RetrievedChunk


def chunk(number: int = 1) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="c1",
        document_id="d1",
        document_title="Ta'til siyosati",
        filename="tatil.pdf",
        page_number=3,
        content="Yillik haq to'lanadigan ta'til 24 ish kunini tashkil qiladi.",
        score=0.82,
    )


@pytest.fixture
def mock_embedding(monkeypatch):
    async def fake_embed(_question: str):
        return [0.01] * 8

    monkeypatch.setattr(rag_module, "embed_query", fake_embed)


@pytest.mark.asyncio
async def test_no_retrieval_returns_refusal_without_calling_llm(monkeypatch, mock_embedding):
    async def fake_search(*_args, **_kwargs):
        return []

    async def forbidden(*_args, **_kwargs):
        raise AssertionError("LLM must not be called when nothing was retrieved")

    monkeypatch.setattr(rag_module, "semantic_search", fake_search)
    monkeypatch.setattr(rag_module, "generate_answer", forbidden)

    result = await rag_module.answer_question(None, "Ta'til necha kun?")

    assert result.answer == REFUSAL_MESSAGE
    assert result.sources == []
    assert result.retrieved_count == 0


@pytest.mark.asyncio
async def test_ungrounded_answer_is_replaced_by_refusal(monkeypatch, mock_embedding):
    async def fake_search(*_args, **_kwargs):
        return [chunk()]

    async def fake_generate(*_args, **_kwargs):
        return LLMAnswer(answer="Ta'til 30 kun.", citations=[])

    monkeypatch.setattr(rag_module, "semantic_search", fake_search)
    monkeypatch.setattr(rag_module, "generate_answer", fake_generate)

    result = await rag_module.answer_question(None, "Ta'til necha kun?")

    assert result.answer == REFUSAL_MESSAGE
    assert result.sources == []


@pytest.mark.asyncio
async def test_grounded_answer_returns_verified_sources(monkeypatch, mock_embedding):
    async def fake_search(*_args, **_kwargs):
        return [chunk()]

    async def fake_generate(*_args, **_kwargs):
        return LLMAnswer(answer="Ta'til 24 ish kuni [1].", citations=[1, 99])

    monkeypatch.setattr(rag_module, "semantic_search", fake_search)
    monkeypatch.setattr(rag_module, "generate_answer", fake_generate)

    result = await rag_module.answer_question(None, "Ta'til necha kun?")

    assert result.answer == "Ta'til 24 ish kuni [1]."
    assert len(result.sources) == 1
    assert result.sources[0]["page"] == 3
    assert result.sources[0]["document_title"] == "Ta'til siyosati"
