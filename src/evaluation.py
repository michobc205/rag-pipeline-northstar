"""Evaluation: run every question through the pipeline and score the results."""

import argparse
import json
import re
import subprocess
import time
from datetime import date
from pathlib import Path

from src.config import CHUNK_SETTING, EMBED_TITLE, MIN_SCORE, TOP_K
from src.pipeline import RAGPipeline, make_generator
from src.retrieval import MODEL_NAME, MODEL_REVISION

JUDGE_SYSTEM = (
    "You are a strict reviewer of answers from a support assistant. You get a question, "
    "a list of KEY FACTS, the EVIDENCE the assistant was allowed to use, and its ANSWER. "
    "Do two checks.\n"
    "1. key_facts: for every key fact, say if the ANSWER states it. The same meaning is enough, "
    "the exact words are not needed.\n"
    "2. claims: split the ANSWER into small factual claims. For every claim, say if the EVIDENCE "
    "fully supports it. A claim that is not in the EVIDENCE is NOT supported, even if it is true "
    "in the real world.\n"
    "Reply with JSON only, no other text, in this form: "
    '{"key_facts": [{"fact": "...", "covered": true}], "claims": [{"claim": "...", "supported": true}]}'
)


# ---------- the word rubric (deterministic) ----------

def term_coverage(answer: str, terms: list[str]) -> float:
    """Share of required terms that appear literally in the answer (case ignored)."""
    text = answer.lower()
    return sum(term.lower() in text for term in terms) / len(terms)


def literal_support(answer: str, evidence_texts: list[str]) -> bool:
    """Baseline mode only: every answer line is a verbatim copy of an evidence text."""
    lines = [re.sub(r"\s*\[[^\]]+\]\s*$", "", line).strip() for line in answer.splitlines() if line.strip()]
    return bool(lines) and all(any(line in text for text in evidence_texts) for line in lines)


# ---------- the judge (a model, checked by us) ----------

def parse_json(text: str):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


def judge_answer(complete, question: str, key_facts: list[str], evidence_text: str, answer: str) -> dict:
    user = (
        f"Question: {question}\n\nKEY FACTS:\n" + "\n".join(f"- {f}" for f in key_facts)
        + f"\n\nEVIDENCE:\n{evidence_text}\n\nANSWER:\n{answer}"
    )
    try:
        raw = complete([{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}])
    except Exception as error:  # the judge failed: leave this case unrated
        return {"relevance": None, "faithfulness": None, "error": f"judge call failed: {str(error)[:100]}"}
    data = parse_json(raw)
    if not data or "key_facts" not in data or "claims" not in data:
        return {"relevance": None, "faithfulness": None, "error": "judge reply was not valid JSON"}
    facts, claims = data["key_facts"], data["claims"]
    relevance = sum(bool(f.get("covered")) for f in facts) / len(facts) if facts else None
    faithfulness = sum(bool(c.get("supported")) for c in claims) / len(claims) if claims else None
    unsupported = [c.get("claim", "") for c in claims if not c.get("supported")]
    missing = [f.get("fact", "") for f in facts if not f.get("covered")]
    return {"relevance": relevance, "faithfulness": faithfulness, "missing_facts": missing,
            "unsupported_claims": unsupported, "error": None}


# ---------- one case ----------

def doc_of(chunk_id: str) -> str:
    return chunk_id.rsplit("-", 1)[0]


def evaluate_case(pipeline: RAGPipeline, case: dict, judge_complete=None) -> dict:
    supported = not case["should_abstain"]
    try:
        result = pipeline.ask(case["question"])
    except Exception as error:  # for example a rate limit that did not clear
        record = {"id": case["id"], "question": case["question"], "supported": supported,
                  "expected": case["expected_sources"], "status": "error",
                  "reason": f"{type(error).__name__}: {str(error)[:100]}", "answer": "", "citations": [],
                  "evidence_ids": [], "top_score": 0.0, "events": [], "decision_correct": False}
        if supported:  # a failed call counts as a miss on every answerable-question metric
            record.update(recall=0.0, hit=0.0, rr=0.0, terms=0.0, citation_correct=False)
        return record

    retrieved_docs = [doc_of(c) for c in result.evidence_ids]
    record = {
        "id": case["id"], "question": case["question"], "supported": supported,
        "expected": case["expected_sources"], "status": result.status, "reason": result.reason,
        "answer": result.answer, "citations": result.citations, "evidence_ids": result.evidence_ids,
        "top_score": result.top_score, "events": result.events,
        "decision_correct": result.status == ("answered" if supported else "abstained"),
    }
    if supported:
        expected = set(case["expected_sources"])
        record["recall"] = len(expected & set(retrieved_docs)) / len(expected)
        record["hit"] = float(bool(expected & set(retrieved_docs)))
        rank = next((i for i, d in enumerate(retrieved_docs, 1) if d in expected), None)
        record["rr"] = 1 / rank if rank else 0.0
        answered = result.status == "answered"
        record["terms"] = term_coverage(result.answer, case["required_terms"]) if answered else 0.0
        cited = set(result.citations)
        record["citation_correct"] = answered and bool(cited & expected) and cited <= expected
    if result.status == "answered":
        evidence = [pipeline.retriever.chunks[c] for c in result.evidence_ids]
        record["literal_support"] = literal_support(result.answer, [c.text for c in evidence])
        if judge_complete:
            cited_chunks = [c for c in evidence if c.document_id in set(result.citations)] or evidence
            evidence_text = "\n\n".join(f"[{c.document_id}] {c.text}" for c in cited_chunks)
            key_facts = case["required_terms"] or ["(none: this question has no answer in the knowledge base)"]
            record["judge"] = judge_answer(judge_complete, case["question"], key_facts, evidence_text, result.answer)
    return record


# ---------- the numbers ----------

def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def summarize(records: list[dict], live: bool, judged: bool) -> dict:
    sup = [r for r in records if r["supported"]]
    answered = [r for r in records if r["status"] == "answered"]
    # relevance by the judge: a false abstention scores 0, an unrated answer is left out
    judge_rel = [(0.0 if r["status"] != "answered" else r.get("judge", {}).get("relevance")) for r in sup]
    return {
        "cases": len(records), "supported": len(sup), "unsupported": len(records) - len(sup),
        "recall": mean(r["recall"] for r in sup), "hit": mean(r["hit"] for r in sup), "mrr": mean(r["rr"] for r in sup),
        "terms": mean(r["terms"] for r in sup),
        "citation": mean(float(r["citation_correct"]) for r in sup),
        "decision": mean(float(r["decision_correct"]) for r in records),
        "false_answers": sum(1 for r in records if not r["supported"] and r["status"] == "answered"),
        "false_abstentions": sum(1 for r in sup if r["status"] == "abstained"),
        "errors": sum(1 for r in records if r["status"] == "error"),
        "judge_relevance": mean(judge_rel) if judged else None,
        "judge_faithfulness": mean(r["judge"]["faithfulness"] for r in answered if "judge" in r) if judged else None,
        "judge_unrated": sum(1 for r in answered if "judge" in r and r["judge"]["error"]) if judged else 0,
        "literal_faithfulness": None if live else mean(float(r["literal_support"]) for r in answered),
    }


def fmt(value) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def git_version() -> str:
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "data"], capture_output=True, text=True).stdout.strip()
        return f"{head} ({'uncommitted changes in src/data' if dirty else 'clean'})"
    except OSError:
        return "unknown"


def write_report(records, summary, generator_mode, cases_path, out: Path, judged: bool) -> None:
    live = generator_mode.startswith("live")
    lines = [
        f"# Evaluation results: {cases_path.name}", "", "## Configuration", "",
        f"- Date: {date.today().isoformat()}",
        f"- Code version: {git_version()}",
        f"- Question set: `{cases_path.name}` ({summary['cases']} questions: {summary['supported']} answerable, {summary['unsupported']} not answerable)",
        f"- Generation mode: {generator_mode}",
        f"- Embedding model: `{MODEL_NAME}`, revision `{MODEL_REVISION}`",
        "- Vector store: Qdrant (local mode, in memory), cosine similarity, rebuilt from the Markdown sources on every run",
        f"- Chunking: `{CHUNK_SETTING}`, title in the embedding: {EMBED_TITLE}",
        f"- Retrieval: top_k={TOP_K}, answer gate (best safe chunk) = {MIN_SCORE}",
        f"- Judge: {'Groq model, same as the generator, temperature 0' if judged else 'not used'}", "",
        "## Results", "", "| Metric | Score |", "| --- | ---: |",
        f"| Retrieval recall@{TOP_K} (answerable questions) | {fmt(summary['recall'])} |",
        f"| Retrieval HitRate@{TOP_K} | {fmt(summary['hit'])} |",
        f"| Mean reciprocal rank (MRR@{TOP_K}) | {fmt(summary['mrr'])} |",
        f"| Answer relevance, word rubric (required terms found literally) | {fmt(summary['terms'])} |",
        f"| Answer relevance, judge (key facts covered by meaning) | {fmt(summary['judge_relevance'])} |",
        f"| Citation correctness | {fmt(summary['citation'])} |",
        f"| Faithfulness, word rubric (verbatim support; baseline only) | {fmt(summary['literal_faithfulness'])} |",
        f"| Faithfulness, judge (claims supported by the cited evidence) | {fmt(summary['judge_faithfulness'])} |",
        f"| Decision accuracy (answer when answerable, abstain when not) | {fmt(summary['decision'])} |",
        f"| False answers (not answerable, but answered) | {summary['false_answers']} |",
        f"| False abstentions (answerable, but abstained) | {summary['false_abstentions']} |",
        f"| Errors (a call failed; count as wrong) | {summary['errors']} |",
        f"| Judge verdicts unrated | {summary['judge_unrated']} |", "",
        "## Metric rubric", "",
        "- recall@k, HitRate@k and MRR use the safe chunks the pipeline retrieved (unsafe chunks removed), before the gate. They are scored on answerable questions only. Labels are on document level.",
        "- Word rubric, relevance: share of the required terms found literally (case ignored) in the answer. A false abstention scores 0. Paraphrases are undercounted.",
        "- Judge, relevance: a model checks each key fact (the required terms) by meaning. A false abstention scores 0.",
        "- Citation correctness: the answer cites at least one expected source and nothing outside the expected sources. A false abstention is incorrect.",
        "- Faithfulness, word rubric: every answer line is a verbatim copy of a cited evidence text. Only meaningful in baseline mode, where the answer is copied; not rated for live answers.",
        "- Faithfulness, judge: share of the answer's claims that the cited evidence fully supports. Only answers that were given are judged.",
        "- Decision accuracy: answered for answerable questions and abstained for not answerable ones. Blocked, invalid-citation and error outcomes count as wrong.", "",
        "## Per-question results", "",
        "| ID | Expected | Retrieved chunks | Top score | Status | Cited | Terms | Judge relevance | Judge faithful |",
        "| --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: |",
    ]
    for r in records:
        j = r.get("judge", {})
        status = r["status"] + (f" ({r['reason']})" if r["reason"] else "")
        lines.append(
            f"| {r['id']} | {', '.join(r['expected']) or '-'} | {', '.join(r['evidence_ids']) or '-'} | {r['top_score']:.3f} | "
            f"{status} | {', '.join(r['citations']) or '-'} | {fmt(r.get('terms'))} | {fmt(j.get('relevance'))} | {fmt(j.get('faithfulness'))} |"
        )
    events = [f"{r['id']}: {e}" for r in records for e in r["events"]]
    lines += ["", "## Safety events", ""] + ([f"- {e}" for e in events] or ["- none"])
    notes = [f"- {r['id']}: {r['judge']['error']}" for r in records if r.get("judge", {}).get("error")]
    notes += [f"- {r['id']}: {r['reason']}" for r in records if r["status"] == "error"]
    if notes:
        lines += ["", "## Problems during the run", ""] + notes
    lines += ["", "## Answers and judge notes", ""]
    for r in records:
        lines.append(f"### {r['id']}: {r['question']}")
        lines.append(f"- Answer: {r['answer'] or '(none)'}")
        j = r.get("judge", {})
        if j.get("missing_facts"):
            lines.append(f"- Judge: key facts not covered: {'; '.join(j['missing_facts'])}")
        if j.get("unsupported_claims"):
            lines.append(f"- Judge: claims not supported: {'; '.join(j['unsupported_claims'])}")
        lines.append("")
    out.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps({"summary": summary, "records": records}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate the pipeline on a question set.")
    parser.add_argument("--cases", default="data/evaluation/questions.json")
    parser.add_argument("--mode", choices=["baseline", "live"], default="baseline")
    parser.add_argument("--out", default=None, help="output path without extension")
    parser.add_argument("--no-judge", action="store_true", help="live mode without the judge")
    args = parser.parse_args()

    cases_path = Path(args.cases)
    out = Path(args.out or f"reports/evaluation_{cases_path.stem}_{args.mode}")
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    generator = make_generator(args.mode)
    judged = args.mode == "live" and not args.no_judge
    judge_complete = generator.complete if judged else None
    pipeline = RAGPipeline(generator)

    records = []
    for case in cases:
        records.append(evaluate_case(pipeline, case, judge_complete))
        r = records[-1]
        print(f"{r['id']}: {r['status']:<14} score {r['top_score']:.3f}  decision {'ok' if r['decision_correct'] else 'WRONG'}")
        if args.mode == "live":
            time.sleep(1)  # be gentle with the free plan
    summary = summarize(records, live=args.mode == "live", judged=judged)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_report(records, summary, generator.mode, cases_path, out, judged)
    print(f"\nDecision accuracy {fmt(summary['decision'])}, errors {summary['errors']}.")
    print(f"Saved: {out.with_suffix('.md')} and {out.with_suffix('.json')}")