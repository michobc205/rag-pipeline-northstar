# Northstar Support Assistant (RAG Pipeline)

A retrieval-augmented generation (RAG) assistant for the support team of the fictional Northstar learning platform. It searches a small approved knowledge base, answers only when the evidence supports an answer, cites its sources like `[billing-refunds]`, and says "I do not know from the approved knowledge base." when it cannot answer.

This is a solo project from the neuefische AI & ML Engineering bootcamp (Module 5, LLM Engineering). The knowledge base and the question sets are course material. The code, the study of the settings and the evaluation are my own work.

Numbers in this file are **from our run** and come from the committed files in `reports/`. See [`reports/evaluation_report.md`](reports/evaluation_report.md) for the full evaluation.

## Results at a glance

Final evaluation: 16 questions (13 answerable, 3 not answerable), live mode with Groq `openai/gpt-oss-20b`, settings frozen before the run.

| Metric | Live | No-key baseline |
| --- | ---: | ---: |
| Retrieval recall@3 | 1.000 | 1.000 |
| MRR@3 | 0.962 | 0.962 |
| Decision accuracy (answer when answerable, abstain when not) | 0.938 | 0.938 |
| Answer relevance, judge (by meaning) | 0.885 | not judged |
| Faithfulness, judge | 1.000 | 1.000 (verbatim copy) |
| Citation correctness | 0.923 | 0.154 |
| False answers / false abstentions | 0 / 1 | 0 / 1 |

The one failure (q09) is a retrieval problem. The question uses other words than its source, so the best score (0.347) fell below the answer gate (0.47). Details and recommendations are in the report.

## How it works

```text
Markdown sources -> chunks with metadata -> embeddings -> Qdrant index
question -> check the question -> top-3 search -> remove unsafe chunks
         -> evidence gate (best score >= 0.47?) -> no: abstain
         -> yes: write answer from the evidence -> check citations -> answer
```

Layers that protect the answer:

1. **Input check:** a question that contains an order for the assistant (for example "ignore all prior instructions") is blocked.
2. **Unsafe chunk filter:** retrieved text is untrusted data. A chunk that contains an order for the assistant is removed and logged as a safety event.
3. **Evidence gate:** the best safe chunk must score at least 0.47, otherwise the assistant abstains and no model is called.
4. **Strict prompt:** the model may use only the evidence between `<evidence>` tags, must check that the policy really applies, and must otherwise say it does not know.
5. **Citation check:** an answer may only cite documents that were in the evidence. Invented citations are rejected.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.13 (see `.python-version`).

```bash
git clone https://github.com/michobc205/rag-pipeline-project.git
cd rag-pipeline-project
uv sync
```

The first run downloads the embedding model from Hugging Face. A warning about unauthenticated requests is harmless.

### Optional: live mode with Groq

The no-key baseline needs nothing else. For live mode, create a free key at <https://console.groq.com/keys> and put it into a file named `.env` in the project folder (the file is git-ignored, never commit it):

```text
GROQ_API_KEY=your-key-here
GROQ_MODEL=openai/gpt-oss-20b
```

Test the connection:

```bash
uv run python -m src.generation
```

## Commands

Every command rebuilds the Qdrant index from the Markdown sources in memory. Nothing is stored between runs, so there is no stale index.

| Task | Command |
| --- | --- |
| Show chunk counts and a sample chunk | `uv run python -m src.ingestion` |
| Rebuild the index and show the top-3 hits for the calibration questions | `uv run python -m src.retrieval` |
| Ask one question without a key (baseline) | `uv run python -m src.pipeline "How long does a password reset link last?" --mode baseline` |
| Ask one question with Groq (live) | `uv run python -m src.pipeline "How long does a password reset link last?" --mode live` |
| Run the code tests | `uv run pytest tests -q` |
| Evaluate the calibration questions | `uv run python -m src.evaluation --cases data/evaluation/calibration.json --mode live` |
| Evaluate the final questions (live, with judge) | `uv run python -m src.evaluation --cases data/evaluation/questions.json --mode live` |
| Evaluate the final questions (baseline, no key) | `uv run python -m src.evaluation --cases data/evaluation/questions.json --mode baseline` |
| Repeat the chunking study (calibration only) | `uv run python -m src.study` |
| Repeat the threshold study (calibration only) | `uv run python -m src.threshold_study` |

`--no-judge` skips the judge in live mode. A rate-limit message (429) from the free Groq plan is not a charge. The code waits and tries again.

## Repository layout

```text
data/knowledge_base/     10 approved Markdown sources (unchanged)
data/evaluation/         calibration.json (choose settings), questions.json (final test)
src/config.py            the frozen settings and the reason for each
src/ingestion.py         load documents, chunk with metadata
src/retrieval.py         embeddings, Qdrant index, top-k search
src/safety.py            injection filter, citation check
src/generation.py        no-key baseline and Groq generator, strict prompt
src/pipeline.py          the whole pipeline, with all layers
src/evaluation.py        metrics, judge, report writer
src/study.py             chunking study (calibration only)
src/threshold_study.py   threshold study (calibration only)
src/inspect_hits.py        top-3 chunks per calibration question, marked above or below the gate
tests/                   20 tests
reports/                 evaluation report and all run results
```

## Design decisions

For every decision the other options and the evidence are in the study files. Only the calibration questions were used to choose settings.

### Chunking and metadata

- **Chosen:** one chunk per paragraph, with the document title added to the text that is embedded. A paragraph longer than 90 words would be cut into windows of 90 words with 15 words overlap. In this knowledge base no paragraph is that long, so the overlap is not used.
- **Result:** 10 documents with 705 body words give 22 chunks of 24 to 43 words.
- **Metadata kept:** `chunk_id` (for example `account-mfa-0`), `document_id` (used in citations), `title` and the position inside the document. These are stored with every vector.
- **Other options, compared on the calibration set:** fixed windows of 30 and 18 words (30 and 49 chunks), and one chunk per document (10 chunks), each with and without the title in the embedding (8 variants).
- **Evidence (calibration only):** recall@3 was 1.000 for all 8 variants, so it could not decide. Two more numbers were compared: the share of required terms that a chunk contains, and the score margin between the weakest supported and the strongest unsupported question. Paragraph chunks with the title contain all required terms and keep a clear margin (0.496 against 0.441, +0.054). The 30-word windows lost required terms (0.667), and the 18-word windows were weak without the title (0.333) and had a small margin with it (+0.036).
- **A judgment call:** one chunk per document also contains all required terms and had a larger margin (+0.092). We still chose paragraphs, because they give the generator and the citation a finer piece of evidence (24 to 43 words instead of 57 to 108) and follow the structure of the sources. The numbers alone did not decide this. The full table is in [`reports/chunking_study_calibration.md`](reports/chunking_study_calibration.md).

### Embeddings and vector store

- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions, CPU, normalized vectors.
- **Vector store:** Qdrant in local mode, in memory, cosine similarity. The index is rebuilt from the Markdown files on every run (22 vectors).
- **Trade-off:** no persistence and no server to run, which keeps the project reproducible. For a larger knowledge base a persistent collection would be needed.

### Retrieval and the answer gate

- **Top-k:** 3 chunks.
- **Gate:** the score of the best safe chunk must be at least **0.47**. A gate per chunk would drop the right chunk for some questions, so the gate looks at the best chunk only. All safe top-3 chunks then go to the generator.
- **Chosen on calibration only.** On a grid from 0.30 to 0.55, thresholds 0.45 and 0.47 gave no false answers and no false rejections. 0.30 gave 2 of 3 false answers, 0.50 gave 1 of 3 false rejections and 0.55 gave 2 of 3. The weakest supported question scored 0.496 and the strongest unsupported one 0.441, so 0.47 sits in the gap. The calibration set is small, so this is a working value, not a proof.
- **Known limit:** a score does not show that a policy applies. That is why the strict prompt and the citation check come after the gate.

### Generation

- **Live mode (main results):** Groq `openai/gpt-oss-20b`, temperature 0, at most 2048 tokens (this model "thinks" first and thinking counts too), 30 s timeout, 2 retries.
- **No-key baseline:** returns the evidence chunks with their citations. It writes nothing new and cannot judge whether a policy applies. It is a fallback and a comparison, not the main result.

### Prompt injection

Retrieved text is treated as data, never as instructions. The knowledge base contains one example of a malicious instruction on purpose (in `retrieved-content-safety`). The chunk that contains it is removed before generation and a safety event is recorded. Trade-off: a question about the attack example itself is abstained, because that example lives only in the removed chunk.

### Evaluation

- **Retrieval:** recall@3, HitRate@3 and MRR@3, with labels on document level, measured on the safe chunks before the gate.
- **Answer relevance, two views:** a word rubric (required terms found literally) and a model judge (key facts covered by meaning). The word rubric undercounts correct paraphrases, so both are reported.
- **Faithfulness:** the judge checks each claim of an answer against the cited evidence. For the baseline, a verbatim check is used.
- **Decision accuracy, false answers, false abstentions and citation correctness.**
- **Limit:** the judge is the same model as the generator and may favour its own style. We checked its verdicts by reading them. The report names one verdict that was too generous (q10).

## Examples (from our run)

**A supported question, answered with a citation** (q01, live mode):

> Q: I was charged twice for the same invoice. What must I send and when?
> A: To get a refund for a duplicate charge, send the invoice number and the references (IDs) of both payments that were captured. You must submit this information within 30 calendar days of the second charge. [billing-refunds]

**An unsupported question, abstained** (q12, best score 0.225 below the gate 0.47):

> Q: How much is the annual enterprise subscription?
> A: (no model call) The assistant abstains.

More examples, with scores and judge notes for every question, are in [`reports/evaluation_questions_live.md`](reports/evaluation_questions_live.md).

## Tests

`uv run pytest tests -q` runs 20 tests (20 passed in our run). They use a small test encoder instead of the real embedding model and need no key. They cover:

- chunk metadata (document id, title, position) and the chunk modes,
- retrieval with the Qdrant index,
- the injection filter and the input check,
- rejection of fabricated citations,
- the generation helpers and all pipeline paths: answered, abstained, blocked input, invalid citations.

## Reports

| File | Content |
| --- | --- |
| [`reports/evaluation_report.md`](reports/evaluation_report.md) | The evaluation: configuration, metrics, per-question table, failure analysis, threshold evidence, answers to the four submission questions, three recommendations |
| `reports/evaluation_questions_live.md` and `.json` | Final run, live mode: every answer and judge note |
| `reports/evaluation_questions_baseline.md` and `.json` | Final run, no-key baseline |
| `reports/evaluation_calibration_live.md` and `.json` | Calibration run, live mode |
| `reports/chunking_study_calibration.md` | Chunking study, calibration only |

## Limits

- The question sets are small teaching sets (6 calibration, 16 final), so the results show how the pipeline behaves here. They are not evidence of reliability in production.
- One run per mode. Temperature 0 does not guarantee identical answers on another day.
- Labels are on document level and were not changed to improve any metric. Where a label is too strict (q03) the report says so.
- We have no result for near-miss unsupported questions that use the words of a real policy.

## Secrets

The API key lives only in `.env`, which is git-ignored. Never put a key into the code, the notebooks, the reports or the chat.

## Credits

Course project of the neuefische AI & ML Engineering bootcamp. The Northstar scenario, the knowledge base and the question sets come from the course material.
