"""Threshold study on the CALIBRATION set only: which score gate separates the questions?"""

import json
from pathlib import Path

from src.config import CHUNK_SETTING, EMBED_TITLE, TOP_K
from src.retrieval import Embedder, build_retriever

CALIBRATION = Path("data/evaluation/calibration.json")
GRID = [0.30, 0.35, 0.40, 0.45, 0.47, 0.50, 0.55]


def top1_table(retriever, cases: list[dict]) -> list[dict]:
    rows = []
    for case in cases:
        top = retriever.search(case["question"], top_k=TOP_K)[0]
        rows.append(
            {
                "id": case["id"],
                "supported": not case["should_abstain"],
                "score": top.score,
                "chunk": top.chunk.chunk_id,
                "right_source": top.chunk.document_id in case["expected_sources"],
            }
        )
    return rows


if __name__ == "__main__":
    cases = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    rows = top1_table(build_retriever(CHUNK_SETTING, Embedder(), EMBED_TITLE), cases)

    print(f"Frozen setting: {CHUNK_SETTING}, title in embedding: {EMBED_TITLE}, top_k={TOP_K}\n")
    print("| Question | Should answer | Top-1 score | Top-1 chunk | Top-1 from the right source |")
    print("| --- | --- | ---: | --- | --- |")
    for r in rows:
        right = ("yes" if r["right_source"] else "NO") if r["supported"] else "n/a"
        print(f"| {r['id']} | {'yes' if r['supported'] else 'no'} | {r['score']:.3f} | {r['chunk']} | {right} |")

    print("\n| Threshold | False answers (unsupported passes the gate) | False rejections (supported is blocked) |")
    print("| ---: | ---: | ---: |")
    for t in GRID:
        false_answers = sum(1 for r in rows if not r["supported"] and r["score"] >= t)
        false_rejections = sum(1 for r in rows if r["supported"] and r["score"] < t)
        print(f"| {t:.2f} | {false_answers} of 3 | {false_rejections} of 3 |")