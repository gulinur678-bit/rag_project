import logging
import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embeddings import EmbeddingError, embed_query
from app.services.llm import REFUSAL_MESSAGE, LLMError, generate_answer
from app.services.retrieval import RetrievedChunk, semantic_search

logger = logging.getLogger(__name__)


class RAGServiceError(RuntimeError):
    """Raised when the AI provider or retrieval layer is unavailable."""


@dataclass(frozen=True)
class RAGAnswer:
    answer: str
    sources: list[dict]
    retrieved_count: int


def validate_citations(raw_citations: list[int], chunk_count: int) -> list[int]:
    """Keep only in-range citation numbers, de-duplicated, in given order."""
    valid: list[int] = []
    seen: set[int] = set()
    for value in raw_citations:
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        if 1 <= value <= chunk_count and value not in seen:
            valid.append(value)
            seen.add(value)
    return valid


def sanitize_answer_markers(answer: str, allowed_refs: list[int]) -> str:
    """Remove citation markers that do not map to a real retrieved source."""
    allowed = set(allowed_refs)

    def replace(match: re.Match[str]) -> str:
        numbers = [int(part) for part in re.findall(r"\d+", match.group(0))]
        kept = [str(number) for number in numbers if number in allowed]
        return "".join(f"[{number}]" for number in kept)

    cleaned = re.sub(r"(\[\d+\])(?:\s*\[\d+\])*", replace, answer)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def _snippet(content: str, max_chars: int = 320) -> str:
    compact = re.sub(r"\s+", " ", content).strip()
    if len(compact) <= max_chars:
        return compact
    return compact[:max_chars].rsplit(" ", 1)[0] + "…"


def build_sources(chunks: list[RetrievedChunk], refs: list[int]) -> list[dict]:
    sources: list[dict] = []
    for ref in refs:
        chunk = chunks[ref - 1]
        sources.append(
            {
                "ref": ref,
                "document_id": str(chunk.document_id),
                "document_title": chunk.document_title,
                "filename": chunk.filename,
                "page": chunk.page_number,
                "snippet": _snippet(chunk.content),
                "score": chunk.score,
            }
        )
    return sources


async def answer_question(
    session: AsyncSession,
    question: str,
    history: list[tuple[str, str]] | None = None,
) -> RAGAnswer:
    """Full RAG flow: embed → retrieve → ground → generate → cite.

    Refuses to answer when retrieval finds nothing relevant or when the model
    cannot ground its answer in the retrieved passages.
    """
    try:
        query_vector = await embed_query(question)
    except EmbeddingError as exc:
        raise RAGServiceError(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Embedding request failed")
        raise RAGServiceError("Embedding xizmatida xatolik yuz berdi.") from exc

    chunks = await semantic_search(session, query_vector)
    if not chunks:
        return RAGAnswer(answer=REFUSAL_MESSAGE, sources=[], retrieved_count=0)

    try:
        llm_answer = await generate_answer(question, chunks, history)
    except LLMError as exc:
        raise RAGServiceError(str(exc)) from exc

    refs = validate_citations(llm_answer.citations, len(chunks))
    if not refs:
        # Ungrounded answer — never show it to the user.
        logger.info("Dropping ungrounded LLM answer for question: %.120s", question)
        return RAGAnswer(answer=REFUSAL_MESSAGE, sources=[], retrieved_count=len(chunks))

    answer = sanitize_answer_markers(llm_answer.answer, refs)
    return RAGAnswer(
        answer=answer,
        sources=build_sources(chunks, refs),
        retrieved_count=len(chunks),
    )
