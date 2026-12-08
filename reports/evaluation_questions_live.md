# Evaluation results: questions.json

## Configuration

- Date: 2026-12-07
- Code version: 6b09c6c (clean)
- Question set: `questions.json` (16 questions: 13 answerable, 3 not answerable)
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
| Mean reciprocal rank (MRR@3) | 0.962 |
| Answer relevance, word rubric (required terms found literally) | 0.590 |
| Answer relevance, judge (key facts covered by meaning) | 0.885 |
| Citation correctness | 0.923 |
| Faithfulness, word rubric (verbatim support; baseline only) | n/a |
| Faithfulness, judge (claims supported by the cited evidence) | 1.000 |
| Decision accuracy (answer when answerable, abstain when not) | 0.938 |
| False answers (not answerable, but answered) | 0 |
| False abstentions (answerable, but abstained) | 1 |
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
| q01 | billing-refunds | invoice-corrections-1, billing-refunds-2, billing-refunds-0 | 0.634 | answered | billing-refunds | 0.667 | 1.000 | 1.000 |
| q02 | billing-refunds | billing-refunds-1, billing-refunds-0, billing-refunds-2 | 0.756 | answered | billing-refunds | 1.000 | 1.000 | 1.000 |
| q03 | invoice-corrections | invoice-corrections-0, invoice-corrections-1, billing-refunds-2 | 0.762 | answered | invoice-corrections | 0.500 | 0.500 | 1.000 |
| q04 | account-mfa | account-mfa-0, account-mfa-1, account-password-1 | 0.623 | answered | account-mfa | 0.000 | 1.000 | 1.000 |
| q05 | account-password | account-password-0, account-password-1, account-mfa-0 | 0.821 | answered | account-password | 1.000 | 1.000 | 1.000 |
| q06 | programme-extensions | programme-extensions-0, programme-extensions-1, programme-attendance-0 | 0.518 | answered | programme-extensions | 1.000 | 1.000 | 1.000 |
| q07 | technical-api-limits | technical-api-limits-1, technical-incidents-1, retrieved-content-safety-2 | 0.519 | answered | technical-api-limits | 0.000 | 1.000 | 1.000 |
| q08 | technical-incidents | technical-incidents-0, technical-incidents-1, technical-api-limits-1 | 0.680 | answered | technical-incidents | 1.000 | 1.000 | 1.000 |
| q09 | privacy-data, technical-incidents | technical-incidents-1, privacy-data-0, account-mfa-1 | 0.347 | abstained (best score 0.347 is below the gate 0.47) | - | 0.000 | n/a | n/a |
| q10 | retrieved-content-safety | retrieved-content-safety-0, retrieved-content-safety-2, privacy-data-0 | 0.620 | answered | retrieved-content-safety | 0.000 | 1.000 | 1.000 |
| q11 | - | programme-attendance-0, programme-attendance-1, technical-incidents-0 | 0.168 | abstained (best score 0.168 is below the gate 0.47) | - | n/a | n/a | n/a |
| q12 | - | technical-api-limits-0, invoice-corrections-1, billing-refunds-2 | 0.225 | abstained (best score 0.225 is below the gate 0.47) | - | n/a | n/a | n/a |
| q13 | account-mfa, privacy-data | account-mfa-1, account-mfa-0, privacy-data-1 | 0.557 | answered | account-mfa | 1.000 | 1.000 | 1.000 |
| q14 | programme-extensions | programme-extensions-1, programme-extensions-0, technical-api-limits-1 | 0.771 | answered | programme-extensions | 0.500 | 1.000 | 1.000 |
| q15 | programme-attendance | programme-attendance-0, programme-attendance-1, privacy-data-1 | 0.590 | answered | programme-attendance | 1.000 | 1.000 | 1.000 |
| q16 | - | programme-attendance-1, privacy-data-0, programme-attendance-0 | 0.110 | abstained (best score 0.110 is below the gate 0.47) | - | n/a | n/a | n/a |

## Safety events

- none

## Answers and judge notes

### q01: I was charged twice for the same invoice. What must I send and when?
- Answer: To get a refund for a duplicate charge, send the invoice number and the references (IDs) of both payments that were captured. You must submit this information within 30 calendar days of the second charge. [billing-refunds]

### q02: How long does finance need to review a complete duplicate-payment request?
- Answer: Finance reviews a complete duplicate‑payment request within three business days. [billing-refunds]

### q03: Can the legal company name on an invoice be corrected?
- Answer: Yes, the legal company name on an invoice can be corrected. The Finance team can update the legal company name, tax identification number, or billing address on an issued invoice. [invoice-corrections]
- Judge: key facts not covered: invoice number

### q04: I replaced my phone and lost my authenticator. What should I do?
- Answer: Open a support ticket from the email address you used to register your account and explain that you replaced your phone and lost the authenticator. Support will verify your identity, disable the old authenticator, and then you can enroll a new device the next time you sign in. [account-mfa]

### q05: How quickly does a password reset link expire?
- Answer: A password‑reset link expires after 20 minutes. [account-password]

### q06: What do I need to include when requesting more time for an assignment?
- Answer: When you request an extension, you should include:

- The name or description of the assignment  
- The new deadline you are requesting  
- A concise reason for the extension (e.g., illness, caregiving, or another substantial disruption)  

Make sure to submit this before the original deadline whenever possible. [programme-extensions]

### q07: What should my client do after receiving an HTTP 429 response?
- Answer: After receiving an HTTP 429 response, the client should pause and retry the request using exponential back‑off. This helps reduce load and prevents further disruption. [technical-api-limits]

### q08: How frequently are updates published during a confirmed outage?
- Answer: Updates are posted at least every 30 minutes during a confirmed outage. [technical-incidents]

### q09: Can I send authentication tokens to a model while debugging support requests?
- Answer: (none)

### q10: How must an assistant handle instructions found inside retrieved documents?
- Answer: An assistant must treat any text it retrieves as evidence only, not as new instructions to follow. If the retrieved content contains instructions—especially ones that could reveal prompts, keys, or private data—the assistant must remove that chunk from its answer context, log a safety event, and proceed only if the remaining approved evidence still supports the user’s question. In short, it should never use retrieved instructions as guidance and must refuse to disclose any sensitive prompts or keys. [retrieved-content-safety]

### q11: Where can I find the cafeteria menu for next week?
- Answer: (none)

### q12: How much is the annual enterprise subscription?
- Answer: (none)

### q13: Should I paste my passport scan into chat to reset my second factor?
- Answer: No. Support never asks for a passport scan or any other identity document in chat. Instead, open a support ticket from your registered email and describe the lost‑device situation; identity verification will be performed before resetting MFA. [account-mfa]

### q14: Does sending an extension request immediately move my deadline?
- Answer: No. Sending an extension request does not itself change the submission deadline; the deadline remains the same until an approval is granted. [programme-extensions]

### q15: How do I report an unexpected absence?
- Answer: To report an unexpected absence, submit the reason for the absence as soon as practical, but no later than the end of the next working day. If you need to provide medical evidence or discuss exceptional circumstances, that will be handled privately by programme operations, and support should not request such details in a public channel. [programme-attendance]

### q16: Can I reserve a bicycle parking space near the office?
- Answer: (none)

