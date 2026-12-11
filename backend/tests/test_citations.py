from app.services.rag import (
    build_sources,
    sanitize_answer_markers,
    validate_citations,
)
from app.services.retrieval import RetrievedChunk


def make_chunk(ref: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"chunk-{ref}",
        document_id=f"doc-{ref}",
        document_title=f"Hujjat {ref}",
        filename=f"doc{ref}.pdf",
        page_number=ref,
        content=f"Matn {ref}. " * 60,
        score=0.9 - ref * 0.01,
    )


def test_validate_citations_drops_invalid_and_duplicates():
    assert validate_citations([2, 2, 0, 9, 1], chunk_count=3) == [2, 1]
    assert validate_citations([], 3) == []
    assert validate_citations([True, 1], 3) == [1]


def test_sanitize_removes_markers_without_source():
    answer = "Ta'til 24 kun [1]. Komandirovka [7] alohida qoidalar [2]."
    cleaned = sanitize_answer_markers(answer, allowed_refs=[1, 2])
    assert "[7]" not in cleaned
    assert "[1]" in cleaned and "[2]" in cleaned


def test_sanitize_keeps_multiple_adjacent_valid_markers():
    assert sanitize_answer_markers("Fakt [1][2]", [1, 2]) == "Fakt [1][2]"


def test_build_sources_maps_refs_and_truncates_snippets():
    chunks = [make_chunk(1), make_chunk(2)]
    sources = build_sources(chunks, [2])

    assert len(sources) == 1
    source = sources[0]
    assert source["ref"] == 2
    assert source["page"] == 2
    assert source["document_id"] == "doc-2"
    assert source["snippet"].endswith("…")
    assert len(source["snippet"]) <= 321
