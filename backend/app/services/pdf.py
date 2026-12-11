"""PDF text extraction — page by page, so citations can point to a page."""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

logger = logging.getLogger(__name__)


class PdfExtractionError(RuntimeError):
    pass


@dataclass(frozen=True)
class PageText:
    page_number: int  # 1-based
    text: str


def clean_text(raw: str) -> str:
    """Normalise whitespace without destroying paragraph structure."""
    text = raw.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(path: Path | str) -> list[PageText]:
    path = Path(path)
    if not path.exists():
        raise PdfExtractionError(f"Fayl topilmadi: {path}")

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise PdfExtractionError("PDF parol bilan himoyalangan, matnni o'qib bo'lmadi.")
        pages: list[PageText] = []
        for index, page in enumerate(reader.pages, start=1):
            try:
                raw = page.extract_text() or ""
            except Exception as exc:  # noqa: BLE001 - one bad page should not kill the doc
                logger.warning("PDF page %s could not be read: %s", index, exc)
                raw = ""
            cleaned = clean_text(raw)
            if cleaned:
                pages.append(PageText(page_number=index, text=cleaned))
        return pages
    except PdfExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise PdfExtractionError(f"PDF faylni o'qishda xatolik: {exc}") from exc
