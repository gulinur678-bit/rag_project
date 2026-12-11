"""Check that the configured AI provider works end to end.

Usage (from the ``backend`` directory):

    .venv/bin/python scripts/check_ai.py

It prints the active provider, model names and embedding dimension, then makes
one embedding call and one chat call. The API key itself is never printed.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.services.embeddings import EmbeddingError, get_openai_client  # noqa: E402


def mask_key(key: str) -> str:
    if not key:
        return "yo'q (bo'sh)"
    if len(key) <= 8:
        return "***"
    return f"{key[:4]}...{key[-4:]} ({len(key)} belgi)"


def describe_provider() -> str:
    if not settings.ai_base_url:
        return "OpenAI (default endpoint)"
    host = urlparse(settings.ai_base_url).netloc or settings.ai_base_url
    return f"OpenAI-compatible: {host}"


async def check_embeddings() -> tuple[bool, str]:
    client = get_openai_client()
    kwargs: dict = {
        "model": settings.openai_embedding_model,
        "input": ["kompaniya ta'til siyosati", "yillik ta'til kunlari"],
    }
    if settings.embedding_send_dimensions:
        kwargs["dimensions"] = settings.embedding_dim

    response = await client.embeddings.create(**kwargs)
    items = list(response.data)
    if len(items) > 1 and all(item.index is not None for item in items):
        items.sort(key=lambda item: item.index)
    vectors = [list(item.embedding) for item in items]
    dims = [len(vector) for vector in vectors]
    detail = f"o'lcham: {dims}"
    if any(dim != settings.embedding_dim for dim in dims):
        detail += f" — EMBEDDING_DIM={settings.embedding_dim} bilan mos EMAS"
        return False, detail
    return True, detail


async def check_chat() -> tuple[bool, str]:
    client = get_openai_client()
    response = await client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=[
            {"role": "system", "content": "Return only JSON: {\"ok\": true}"},
            {"role": "user", "content": "ping"},
        ],
        temperature=0.0,
        max_tokens=20,
    )
    content = (response.choices[0].message.content or "").strip().replace("\n", " ")
    return True, content[:80] or "(bo'sh javob)"


async def main() -> int:
    print("== Bilim AI — AI provayder tekshiruvi ==")
    print(f"Provayder      : {describe_provider()}")
    print(f"Kalit          : {mask_key(settings.openai_api_key)}")
    print(f"Chat modeli    : {settings.openai_chat_model}")
    print(f"Embedding      : {settings.openai_embedding_model} (dim={settings.embedding_dim})")

    if not settings.openai_api_key:
        print("\nXATO: OPENAI_API_KEY bo'sh. .env fayliga kalitni yozing.")
        return 1

    failures = 0

    print("\n[1/2] Embedding chaqiruvi...")
    try:
        ok, detail = await check_embeddings()
    except EmbeddingError as exc:
        ok, detail = False, str(exc)
    except Exception as exc:  # noqa: BLE001 - diagnostic script
        ok, detail = False, f"{type(exc).__name__}: {exc}"
    print(("  OK   " if ok else "  XATO ") + detail)
    failures += 0 if ok else 1

    print("\n[2/2] Chat chaqiruvi...")
    try:
        ok, detail = await check_chat()
    except Exception as exc:  # noqa: BLE001 - diagnostic script
        ok, detail = False, f"{type(exc).__name__}: {exc}"
    print(("  OK   " if ok else "  XATO ") + detail)
    failures += 0 if ok else 1

    if failures:
        print("\nNatija: xatolar bor. Yuqoridagi xabarni tekshiring:")
        print("  .env model nomlari, kalitning to'g'riligi, provayder limitlari.")
        return 1

    print("\nNatija: hammasi ishlayapti. Endi hujjatlarni qayta indekslang:")
    print("  Admin panel -> Hujjatlar -> 'Qayta indekslash' (yoki PDFni qayta yuklang).")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
