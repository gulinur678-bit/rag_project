import re

from app.services.chunking import chunk_pages, split_text
from app.services.pdf import PageText, clean_text


def test_clean_text_normalises_whitespace_but_keeps_paragraphs():
    raw = "  Sarlavha  \r\n\r\n\r\nMatn   bilan\ttab \x00"
    assert clean_text(raw) == "Sarlavha\n\nMatn bilan tab"


def test_short_text_is_one_chunk():
    text = "Qisqa matn."
    assert split_text(text, chunk_size=100, overlap=20) == [text]


def test_long_text_chunks_respect_size_and_have_content():
    paragraph = "Bu kompaniya siyosati haqida batafsil ma'lumot beruvchi jumla. "
    text = paragraph * 40
    chunks = split_text(text, chunk_size=200, overlap=40)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 200 for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)


def test_chunks_do_not_cross_pages_and_are_numbered():
    pages = [
        PageText(page_number=1, text="Birinchi sahifa matni. " * 20),
        PageText(page_number=4, text="To'rtinchi sahifa matni."),
    ]
    chunks = chunk_pages(pages, chunk_size=180, overlap=30)

    assert chunks[0].page_number == 1
    assert chunks[-1].page_number == 4
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.page_number in (1, 4) for chunk in chunks)


def test_empty_pages_produce_no_chunks():
    assert chunk_pages([PageText(page_number=1, text="   ")], 100, 10) == []


def test_invalid_overlap_is_rejected():
    try:
        split_text("x" * 500, chunk_size=100, overlap=100)
    except ValueError as exc:
        assert "overlap" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("ValueError was not raised")


def test_chunk_text_has_no_citation_marker_leftovers_missing_context():
    """Basic sanity: chunker only returns original text fragments."""
    text = re.sub(r"\s+", " ", "Alpha beta gamma. " * 30)
    chunks = split_text(text, 120, 20)
    assert all(chunk in text for chunk in chunks)
