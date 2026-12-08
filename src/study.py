"""Chunking study on the CALIBRATION set only (never on the final questions)."""

import json
from pathlib import Path

from src.retrieval import Embedder, build_retriever
from src.ingestion import SETTINGS

CALIBRATION = Path("data/evaluation/calibration.json")
TOP_K = 3


def evaluate(retriever, cases: list[dict]) -> dict:
    """Retrieval numbers for one configuration."""
    recalls, rrs, coverages = [], [], []
    top1_supported, top1_unsupported = [], []
    for case in cases:
        hits = retriever.search(case["question"], top_k=TOP_K)
        if case["should_abstain"]:
            top1_unsupported.append(hits[0].score)
            continue
        top1_supported.append(hits[0].score)
        expected = set(case["expected_sources"])
        found = {h.chunk.document_id for h in hits}
        recalls.append(len(expected & found) / len(expected))
        rank = next((i for i, h in enumerate(hits, 1) if h.chunk.document_id in expected), None)
        rrs.append(1 / rank if rank else 0.0)
        text = " ".join(h.chunk.text for h in hits).lower()
        terms = case["required_terms"]
        coverages.append(sum(t.lower() in text for t in terms) / len(terms))
    mean = lambda values: sum(values) / len(values)
    return {
        "recall": mean(recalls),
        "mrr": mean(rrs),
        "terms": mean(coverages),
        "weakest_supported": min(top1_supported),
        "strongest_unsupported": max(top1_unsupported),
        "margin": min(top1_supported) - max(top1_unsupported),
    }


def run(embedder) -> list[tuple[str, bool, int, dict]]:
    cases = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    rows = []
    for name in SETTINGS:
        for embed_title in (False, True):
            retriever = build_retriever(name, embedder, embed_title)
            rows.append((name, embed_title, len(retriever.chunks), evaluate(retriever, cases)))
    return rows


def to_table(rows) -> str:
    lines = [
        f"Calibration set only, top_k={TOP_K}. margin = weakest supported top-1 score minus strongest unsupported top-1 score.",
        "",
        "| Chunking | Title in embedding | Chunks | recall@3 | MRR | required terms found | weakest supported | strongest unsupported | margin |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, title, count, m in rows:
        lines.append(
            f"| {name} | {'yes' if title else 'no'} | {count} | {m['recall']:.3f} | {m['mrr']:.3f} | "
            f"{m['terms']:.3f} | {m['weakest_supported']:.3f} | {m['strongest_unsupported']:.3f} | {m['margin']:+.3f} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    table = to_table(run(Embedder()))
    print(table)
    Path("reports").mkdir(exist_ok=True)
    Path("reports/chunking_study_calibration.md").write_text(table + "\n", encoding="utf-8")
    print("\nSaved: reports/chunking_study_calibration.md")