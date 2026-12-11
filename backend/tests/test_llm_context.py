from app.services.llm import build_context
from app.services.retrieval import RetrievedChunk


def make_chunk(number: int, content: str = "Kontent") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"c{number}",
        document_id=f"d{number}",
        document_title=f"Hujjat {number}",
        filename=f"doc{number}.pdf",
        page_number=number,
        content=content,
        score=0.9,
    )


def test_context_blocks_are_numbered_with_source_metadata():
    context = build_context([make_chunk(1), make_chunk(2)])
    assert context.startswith("[1] Manba: Hujjat 1 — doc1.pdf, sahifa 1")
    assert "[2] Manba: Hujjat 2 — doc2.pdf, sahifa 2" in context


def test_context_respects_character_budget():
    chunks = [make_chunk(i, "x" * 500) for i in range(1, 6)]
    context = build_context(chunks, max_chars=1100)
    assert len(context) <= 1200
    assert "[3]" not in context


def test_first_block_is_always_included_even_if_over_budget():
    context = build_context([make_chunk(1, "x" * 500)], max_chars=10)
    assert context.startswith("[1]")
