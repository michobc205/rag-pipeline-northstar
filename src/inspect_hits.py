"""Show the top chunks for every calibration question (calibration set only)."""

import json
from pathlib import Path

from src.config import CHUNK_SETTING, EMBED_TITLE, MIN_SCORE, TOP_K
from src.retrieval import Embedder, build_retriever

CALIBRATION = Path("data/evaluation/calibration.json")

if __name__ == "__main__":
    retriever = build_retriever(CHUNK_SETTING, Embedder(), EMBED_TITLE)
    for case in json.loads(CALIBRATION.read_text(encoding="utf-8")):
        expected = ", ".join(case["expected_sources"]) or "none (should abstain)"
        print(f"\n{case['id']}: {case['question']}\n  expected: {expected}")
        for rank, hit in enumerate(retriever.search(case["question"], top_k=TOP_K), start=1):
            mark = ">= gate" if hit.score >= MIN_SCORE else "below gate"
            print(f"  {rank}. {hit.score:.3f} ({mark}) {hit.chunk.chunk_id}")
            print(f"     {hit.chunk.text[:110]}...")