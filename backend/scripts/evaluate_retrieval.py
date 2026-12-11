"""Retrieval and answer-quality evaluation for Bilim AI.

Usage (from the ``backend`` directory, with the venv activated):

    python scripts/evaluate_retrieval.py            # retrieval only (needs OPENAI_API_KEY)
    python scripts/evaluate_retrieval.py --answers  # + citation / grounding checks (costs tokens)
    python scripts/evaluate_retrieval.py --strict   # non-zero exit when quality gates fail

The script expects the four sample PDFs from ``eval/sample_pdfs`` to be uploaded
and fully indexed first (``make seed-pdfs`` then upload via the admin panel, or
POST them with curl). It reads the same database the API uses.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import unicodedata
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal  # noqa: E402
from app.services.embeddings import EmbeddingError, embed_query  # noqa: E402
from app.services.llm import REFUSAL_MESSAGE  # noqa: E402
from app.services.rag import RAGServiceError, answer_question  # noqa: E402
from app.services.retrieval import semantic_search  # noqa: E402

DATASET_PATH = BACKEND_DIR / "eval" / "dataset.json"

# Minimum acceptance gates for the demo dataset.
TARGET_HIT_RATE = 0.90
TARGET_MRR = 0.80
TARGET_KEYWORD_RECALL = 0.80


def normalize(text: str) -> str:
    """Case-fold, collapse whitespace and strip punctuation noise for matching."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("\u00a0", " ").replace("\u2019", "'")
    text = re.sub(r"[ \t]+", " ", text)
    return text


def contains_keyword(haystack: str, keyword: str) -> bool:
    return normalize(keyword) in normalize(haystack)


def keyword_recall(text: str, keywords: list[str]) -> float:
    if not keywords:
        return 1.0
    found = sum(1 for keyword in keywords if contains_keyword(text, keyword))
    return found / len(keywords)


def citation_refs(answer: str) -> list[int]:
    return [int(number) for number in re.findall(r"\[(\d+)\]", answer)]


class ItemResult:
    def __init__(self, item: dict, top_k: int) -> None:
        self.item = item
        self.top_k = top_k
        self.rank: int | None = None
        self.retrieved_docs: list[str] = []
        self.retrieved_text = ""
        self.keyword_recall = 0.0
        self.answer: str | None = None
        self.answer_recall = 0.0
        self.citation_precision: float | None = None
        self.citations_valid = True
        self.refused: bool | None = None
        self.error: str | None = None

    @property
    def expected_document(self) -> str | None:
        return self.item.get("expected_document")

    @property
    def must_refuse(self) -> bool:
        return bool(self.item.get("must_refuse"))

    @property
    def hit(self) -> bool:
        if self.must_refuse:
            return not self.retrieved_docs or self.rank is None
        return self.rank is not None

    @property
    def passed(self) -> bool:
        if self.error:
            return False
        if self.must_refuse:
            return self.refused is not False
        if not self.hit or self.keyword_recall < 0.5:
            return False
        if self.answer is None:
            return True
        return (
            not self.refused
            and self.answer_recall >= 0.5
            and self.citations_valid
            and (self.citation_precision or 0.0) >= 0.5
        )


async def evaluate_item(session, item: dict, top_k: int, with_answers: bool) -> ItemResult:
    result = ItemResult(item, top_k)
    question = item["question"]
    expected = result.expected_document

    try:
        vector = await embed_query(question)
    except EmbeddingError as exc:
        result.error = str(exc)
        return result

    chunks = await semantic_search(session, vector, top_k=top_k)
    result.retrieved_docs = [chunk.filename for chunk in chunks]
    result.retrieved_text = "\n".join(chunk.content for chunk in chunks)
    result.keyword_recall = keyword_recall(result.retrieved_text, item.get("expected_keywords", []))

    if expected:
        for index, chunk in enumerate(chunks, start=1):
            if chunk.filename == expected:
                result.rank = index
                break

    if not with_answers:
        return result

    try:
        answer = await answer_question(session, question)
    except RAGServiceError as exc:
        result.error = str(exc)
        return result

    result.answer = answer.answer
    result.refused = answer.answer.strip() == REFUSAL_MESSAGE.strip()

    if result.must_refuse:
        return result

    result.answer_recall = keyword_recall(answer.answer, item.get("expected_keywords", []))
    refs = citation_refs(answer.answer)
    source_refs = {source["ref"] for source in answer.sources}
    result.citations_valid = bool(refs) and set(refs).issubset(source_refs)
    if answer.sources:
        correct = sum(
            1 for source in answer.sources if source["filename"] == expected
        )
        result.citation_precision = correct / len(answer.sources)
    else:
        result.citation_precision = 0.0
    return result


def fmt_percent(value: float) -> str:
    return f"{value * 100:5.1f}%"


def print_report(results: list[ItemResult], with_answers: bool) -> dict[str, float]:
    print()
    print("=" * 96)
    print("BILIM AI — RETRIEVAL EVALUATION")
    print("=" * 96)
    header = f"{'ID':<18} {'HIT':<5} {'RANK':<5} {'KW-REC':<7}"
    if with_answers:
        header += f"{'ANS-KW':<7} {'CIT-P':<6} {'CIT-OK':<7} {'REFUSED':<7}"
    header += " STATUS"
    print(header)
    print("-" * 96)

    answerable = [r for r in results if not r.must_refuse]
    hits = sum(1 for r in answerable if r.rank is not None)
    reciprocal = sum(1.0 / r.rank for r in answerable if r.rank is not None)
    recall = (
        sum(r.keyword_recall for r in answerable) / len(answerable) if answerable else 0.0
    )

    for result in results:
        line = (
            f"{result.item['id']:<18} "
            f"{'yes' if result.hit else 'no':<5} "
            f"{(result.rank or '-')!s:<5} "
            f"{fmt_percent(result.keyword_recall):<7}"
        )
        if with_answers:
            precision_text = (
                fmt_percent(result.citation_precision)
                if result.citation_precision is not None
                else "  -  "
            )
            line += (
                f"{fmt_percent(result.answer_recall):<7} "
                f"{precision_text:<6} "
                f"{'yes' if result.citations_valid else 'no':<7} "
                f"{('yes' if result.refused else 'no') if result.refused is not None else '-':<7}"
            )
        line += f" {'PASS' if result.passed else 'FAIL'}"
        print(line)
        if result.error:
            print(f"   └─ error: {result.error}")

    hit_rate = hits / len(answerable) if answerable else 0.0
    mrr = reciprocal / len(answerable) if answerable else 0.0

    print("-" * 96)
    print(
        f"Answerable questions : {len(answerable)} "
        f"(+{len(results) - len(answerable)} must-refuse)"
    )
    top_k_label = results[0].top_k if results else 0
    print(
        f"Hit@{top_k_label:<16}: {fmt_percent(hit_rate)}  "
        f"(target ≥ {fmt_percent(TARGET_HIT_RATE)})"
    )
    print(f"MRR                  : {mrr:.3f}   (target ≥ {TARGET_MRR:.2f})")
    print(
        f"Keyword recall       : {fmt_percent(recall)}  "
        f"(target ≥ {fmt_percent(TARGET_KEYWORD_RECALL)})"
    )

    summary: dict[str, float] = {
        "hit_rate": hit_rate,
        "mrr": mrr,
        "keyword_recall": recall,
    }

    if with_answers:
        answered = [r for r in answerable if r.answer is not None]
        answer_kw = (
            sum(r.answer_recall for r in answered) / len(answered) if answered else 0.0
        )
        valid = sum(1 for r in answered if r.citations_valid)
        precision_values = [
            r.citation_precision for r in answered if r.citation_precision is not None
        ]
        precision = (
            sum(precision_values) / len(precision_values) if precision_values else 0.0
        )
        refusal_items = [r for r in results if r.must_refuse and r.refused is not None]
        refusals_ok = sum(1 for r in refusal_items if r.refused)
        hallucinated = [
            r.item["id"]
            for r in answerable
            if r.refused is False
            and (not r.citations_valid or (r.citation_precision or 0.0) < 0.5)
        ]

        print(f"Answer keyword recall: {fmt_percent(answer_kw)}")
        print(f"Citation precision   : {fmt_percent(precision)}")
        print(
            f"Valid citations      : {valid}/{len(answered)}"
            f"  ·  Refusals correct: {refusals_ok}/{len(refusal_items)}"
        )
        if hallucinated:
            print(f"Potential hallucinations: {', '.join(hallucinated)}")
        else:
            print("Potential hallucinations: none")

        summary.update(
            {
                "answer_keyword_recall": answer_kw,
                "citation_precision": precision,
                "valid_citations": float(valid) / len(answered) if answered else 0.0,
                "refusals_ok": float(refusals_ok),
                "hallucinations": float(len(hallucinated)),
            }
        )

    failed = [r.item["id"] for r in results if not r.passed]
    print("-" * 96)
    print(f"Passed               : {len(results) - len(failed)}/{len(results)}")
    if failed:
        print(f"Failed               : {', '.join(failed)}")
    print("=" * 96)
    return summary


async def run(args: argparse.Namespace) -> int:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    items = dataset["items"]
    top_k = args.top_k or dataset.get("top_k", 6)

    if not items:
        print("Dataset is empty.", file=sys.stderr)
        return 2

    results: list[ItemResult] = []
    async with SessionLocal() as session:
        for index, item in enumerate(items, start=1):
            print(f"[{index}/{len(items)}] {item['id']} …", flush=True)
            results.append(await evaluate_item(session, item, top_k, args.answers))

    summary = print_report(results, args.answers)

    if any(result.error for result in results):
        return 1

    if args.strict:
        gates = [
            summary["hit_rate"] >= TARGET_HIT_RATE,
            summary["mrr"] >= TARGET_MRR,
            summary["keyword_recall"] >= TARGET_KEYWORD_RECALL,
        ]
        if args.answers:
            gates.append(summary.get("hallucinations", 0) == 0)
            gates.append(summary.get("refusals_ok", 0) >= 1)
        if not all(gates):
            print("Strict mode: quality gate failed.", file=sys.stderr)
            return 1

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--answers",
        action="store_true",
        help="also run the full RAG pipeline (LLM calls; requires OPENAI_API_KEY)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit non-zero when quality targets are not met",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="number of chunks to retrieve (defaults to dataset top_k)",
    )
    args = parser.parse_args()

    try:
        exit_code = asyncio.run(run(args))
    except KeyboardInterrupt:
        exit_code = 130
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
