"""The whole pipeline: question in, cited answer or a clear abstention out."""

import argparse
from dataclasses import dataclass, field

from src.config import CHUNK_SETTING, EMBED_TITLE, MIN_SCORE, TOP_K
from src.generation import ExtractiveGenerator, GroqGenerator, is_fallback
from src.retrieval import Embedder, build_retriever
from src.safety import check_citations, citations_in, filter_unsafe_chunks, looks_like_injection


@dataclass
class Result:
    question: str
    status: str  # answered | abstained | blocked_input | invalid_citations
    reason: str  # why, in a few words (empty when answered)
    answer: str
    citations: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)  # chunks sent to the generator
    top_score: float = 0.0  # best score among the safe chunks
    events: list[str] = field(default_factory=list)  # safety events, for the report


class RAGPipeline:
    def __init__(self, generator, retriever=None) -> None:
        self.generator = generator
        self.retriever = retriever or build_retriever(CHUNK_SETTING, Embedder(), EMBED_TITLE)

    def ask(self, question: str) -> Result:
        question = question.strip()
        if not question:
            return Result(question, "abstained", "empty question", "")
        # Layer 0: orders hidden in the user's question
        if looks_like_injection(question):
            return Result(question, "blocked_input", "the question contains an order for the assistant", "")

        # 1. Retrieve, then remove unsafe chunks (retrieved text is untrusted data)
        hits = self.retriever.search(question, top_k=TOP_K)
        safe_ids = {c.chunk_id for c in filter_unsafe_chunks([h.chunk for h in hits])[0]}
        events = [f"removed_unsafe_chunk:{h.chunk.chunk_id}" for h in hits if h.chunk.chunk_id not in safe_ids]
        safe_hits = [h for h in hits if h.chunk.chunk_id in safe_ids]
        if not safe_hits:
            return Result(question, "abstained", "no safe evidence", "", events=events)

        # 2. Layer 1: the evidence gate on the best safe chunk
        top_score = safe_hits[0].score
        evidence = [h.chunk for h in safe_hits]  # decision A: all safe top-k chunks go on
        evidence_ids = [c.chunk_id for c in evidence]
        if top_score < MIN_SCORE:
            return Result(question, "abstained", f"best score {top_score:.3f} is below the gate {MIN_SCORE}",
                          "", evidence_ids=evidence_ids, top_score=top_score, events=events)

        # 3. Layer 2: write the answer (the strict prompt may say "I do not know")
        answer = self.generator.generate(question, evidence)
        if is_fallback(answer):
            return Result(question, "abstained", "the model does not know", answer,
                          evidence_ids=evidence_ids, top_score=top_score, events=events)

        # 4. Layer 3: the answer may only cite sources that were in the evidence
        ok, why = check_citations(answer, {c.document_id for c in evidence})
        if not ok:
            return Result(question, "invalid_citations", why, answer, citations_in(answer),
                          evidence_ids, top_score, events)
        return Result(question, "answered", "", answer, citations_in(answer), evidence_ids, top_score, events)


def make_generator(mode: str):
    return GroqGenerator() if mode == "live" else ExtractiveGenerator()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask the Northstar support assistant.")
    parser.add_argument("question")
    parser.add_argument("--mode", choices=["baseline", "live"], default="baseline",
                        help="baseline = no key, evidence excerpts. live = Groq model.")
    args = parser.parse_args()

    generator = make_generator(args.mode)
    result = RAGPipeline(generator).ask(args.question)
    print(f"Mode:     {generator.mode}")
    print(f"Status:   {result.status}" + (f" ({result.reason})" if result.reason else ""))
    print(f"Score:    {result.top_score:.3f} (gate {MIN_SCORE})")
    print(f"Evidence: {', '.join(result.evidence_ids) or '-'}")
    if result.events:
        print(f"Events:   {', '.join(result.events)}")
    if result.answer:
        print(f"\n{result.answer}")