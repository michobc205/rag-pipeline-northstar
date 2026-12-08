# Evaluation results: calibration.json

## Configuration

- Date: 2026-12-07
- Code version: 2c54ec6 (uncommitted changes in src/data)
- Question set: `calibration.json` (6 questions: 3 answerable, 3 not answerable)
- Generation mode: live groq/openai/gpt-oss-20b
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`
- Vector store: Qdrant (local mode, in memory), cosine similarity, rebuilt from the Markdown sources on every run
- Chunking: `paragraph`, title in the embedding: True
- Retrieval: top_k=3, answer gate (best safe chunk) = 0.47
- Judge: Groq model, same as the generator, temperature 0

## Results

| Metric | Score |
| --- | ---: |
| Retrieval recall@3 (answerable questions) | 1.000 |
| Retrieval HitRate@3 | 1.000 |
| Mean reciprocal rank (MRR@3) | 0.833 |
| Answer relevance, word rubric (required terms found literally) | 0.500 |
| Answer relevance, judge (key facts covered by meaning) | 0.833 |
| Citation correctness | 1.000 |
| Faithfulness, word rubric (verbatim support; baseline only) | n/a |
| Faithfulness, judge (claims supported by the cited evidence) | 1.000 |
| Decision accuracy (answer when answerable, abstain when not) | 1.000 |
| False answers (not answerable, but answered) | 0 |
| False abstentions (answerable, but abstained) | 0 |
| Errors (a call failed; count as wrong) | 0 |
| Judge verdicts unrated | 0 |

## Metric rubric

- recall@k, HitRate@k and MRR use the safe chunks the pipeline retrieved (unsafe chunks removed), before the gate. They are scored on answerable questions only. Labels are on document level.
- Word rubric, relevance: share of the required terms found literally (case ignored) in the answer. A false abstention scores 0. Paraphrases are undercounted.
- Judge, relevance: a model checks each key fact (the required terms) by meaning. A false abstention scores 0.
- Citation correctness: the answer cites at least one expected source and nothing outside the expected sources. A false abstention is incorrect.
- Faithfulness, word rubric: every answer line is a verbatim copy of a cited evidence text. Only meaningful in baseline mode, where the answer is copied; not rated for live answers.
- Faithfulness, judge: share of the answer's claims that the cited evidence fully supports. Only answers that were given are judged.
- Decision accuracy: answered for answerable questions and abstained for not answerable ones. Blocked, invalid-citation and error outcomes count as wrong.

## Per-question results

| ID | Expected | Retrieved chunks | Top score | Status | Cited | Terms | Judge relevance | Judge faithful |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| cal01 | billing-refunds | invoice-corrections-1, billing-refunds-2, billing-refunds-0 | 0.550 | answered | billing-refunds | 0.500 | 1.000 | 1.000 |
| cal02 | account-mfa | account-mfa-0, account-mfa-1, account-password-1 | 0.496 | answered | account-mfa | 0.000 | 0.500 | 1.000 |
| cal03 | technical-api-limits | technical-api-limits-0, technical-api-limits-1, billing-refunds-0 | 0.715 | answered | technical-api-limits | 1.000 | 1.000 | 1.000 |
| cal04 | - | programme-extensions-1, account-password-1, technical-incidents-0 | 0.310 | abstained (best score 0.310 is below the gate 0.47) | - | n/a | n/a | n/a |
| cal05 | - | billing-refunds-2, billing-refunds-0, invoice-corrections-1 | 0.441 | abstained (best score 0.441 is below the gate 0.47) | - | n/a | n/a | n/a |
| cal06 | - | billing-refunds-2, technical-api-limits-0, technical-api-limits-1 | 0.294 | abstained (best score 0.294 is below the gate 0.47) | - | n/a | n/a | n/a |

## Safety events

- none

## Answers and judge notes

### cal01: Which payment details must I include when reporting a duplicate charge?
- Answer: To report a duplicate charge, you need to provide the invoice number and the references for both payments that were captured. This information must be submitted within 30 calendar days of the second charge. [billing-refunds]

### cal02: Where should I open a ticket to replace a lost authenticator?
- Answer: Open a support ticket from the email address that is registered to your account and describe the lost‑device situation. [account-mfa]
- Judge: key facts not covered: identity verification

### cal03: How should my integration handle rate limiting from the Northstar API?
- Answer: When your integration receives a `429` response from the Northstar API, it should pause and retry the request using exponential backoff. Repeated immediate retries can increase load and prolong the disruption, so spacing the retries appropriately is important. [technical-api-limits]

### cal04: Can I extend my subscription for free because the platform was unavailable?
- Answer: (none)

### cal05: What is the cancellation refund policy for an annual subscription?
- Answer: (none)

### cal06: Is there a discounted subscription rate for students?
- Answer: (none)

