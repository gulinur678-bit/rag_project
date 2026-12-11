"""Text chunking.

Chunks never cross page boundaries — this keeps every chunk attributable to an
exact PDF page, which is what makes citations trustworthy.
"""

from dataclasses import dataclass

from app.services.pdf import PageText

_BOUNDARIES = ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ")


@dataclass(frozen=True)
class ChunkData:
    page_number: int
    chunk_index: int
    content: str


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split a single page into overlapping chunks on natural boundaries."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    chunks: list[str] = []
    start = 0
    min_cut = chunk_size // 2  # do not produce tiny chunks just to hit a boundary

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            window = text[start:end]
            cut = -1
            for separator in _BOUNDARIES:
                position = window.rfind(separator)
                if position >= min_cut:
                    cut = position + len(separator)
                    break
            if cut > 0:
                end = start + cut

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks


def chunk_pages(pages: list[PageText], chunk_size: int, overlap: int) -> list[ChunkData]:
    chunks: list[ChunkData] = []
    index = 0
    for page in pages:
        for piece in split_text(page.text, chunk_size, overlap):
            chunks.append(
                ChunkData(page_number=page.page_number, chunk_index=index, content=piece)
            )
            index += 1
    return chunks
