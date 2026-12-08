# Evaluation Report: Northstar Support Assistant (RAG Pipeline)

Author: Michel Mghames. All numbers in this report are **from our run** unless a line says "not run by us".

## 1. Summary

- The assistant answers support questions only from 10 approved Northstar documents. It cites its sources and says "I do not know from the approved knowledge base." when the evidence is weak.
- On the 16 final questions (13 answerable, 3 not answerable) the live pipeline made the right decision on **15 of 16** (decision accuracy 0.938). It never answered a question that has no answer (0 false answers). It refused one answerable question (1 false abstention, q09).
- Retrieval found the right document in the top 3 for every answerable question (recall@3 1.000, MRR@3 0.962).
- Every answer that was given was supported by its cited evidence (faithfulness 1.000 by the judge, confirmed by reading all answers against the sources).
- The one real failure (q09) is a retrieval problem: the question uses other words than the source. A different threshold cannot fix it (see section 5).

## 2. What was run

| Item | Value |
| --- | --- |
| Question sets | `calibration.json` (6 questions) was used to choose settings. `questions.json` (16 questions: 13 answerable, 3 not answerable) is the final test. The final questions were not used to choose any setting. |
| Code version of the final runs | `6b09c6c` (clean, no uncommitted changes) |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, CPU, normalized vectors |
| Vector store | Qdrant, local mode, in memory, cosine similarity, rebuilt from the Markdown files on every run |
| Chunking | one chunk per paragraph (22 chunks), document title added to the text that is embedded |
| Retrieval | top 3 chunks. Chunks flagged as unsafe are removed first. |
| Answer gate (threshold) | the best safe chunk must score at least **0.47**, otherwise the assistant abstains and the model is not called |
| Generation, live mode (main result) | Groq `openai/gpt-oss-20b`, temperature 0, max 2048 tokens, evidence between `<evidence>` tags, answer must cite `[document-id]` |
| Generation, no-key baseline | returns the evidence chunks with their citations. It writes nothing new and cannot judge whether a policy applies. |
| Judge | the same Groq model checks each key fact and each claim (temperature 0). This is a known limit (see section 8). |

Live mode gives the main results. The baseline is shown to see what the model adds. Both used the same frozen settings.

## 3. Results

| Metric | Live (main) | Baseline |
| --- | ---: | ---: |
| Retrieval recall@3 (answerable questions) | 1.000 | 1.000 |
| HitRate@3 | 1.000 | 1.000 |
| MRR@3 | 0.962 | 0.962 |
| Answer relevance, word rubric (required words found literally) | 0.590 | 0.923 |
| Answer relevance, judge (key facts covered by meaning) | 0.885 | not judged |
| Citation correctness | 0.923 | 0.154 |
| Faithfulness, judge (claims supported by cited evidence) | 1.000 | not judged |
| Faithfulness, verbatim copy check | not used | 1.000 |
| Decision accuracy | 0.938 | 0.938 |
| False answers / false abstentions / errors | 0 / 1 / 0 | 0 / 1 / 0 |

How to read the metrics:

- **recall@3 / MRR:** is a source document that contains the answer among the top 3 chunks, and at which rank. MRR 0.962 means one document (for q09) was at rank 2 instead of rank 1.
- **Word rubric:** share of required words found literally. It undercounts correct paraphrases (live 0.590). It also over-rewards copying: the baseline prints three chunks, so the words are almost always somewhere in them (0.923). Neither number alone shows answer quality. This is why we also use the judge.
- **Judge relevance:** the model checks each key fact by meaning. A false abstention scores 0.
- **Citation correctness:** the answer cites an expected source and nothing outside the expected sources. The live model cites only what it used. The baseline prints extra chunks, so it cites extra documents in 11 of 13 answered questions.
- **Faithfulness:** share of the answer's claims that the cited evidence fully supports. For the baseline it is 1.000 by construction, because the text is copied.

Judge relevance 0.885 equals 11.5 of 13: eleven answers fully covered, q03 half covered, q09 zero (abstained).

## 4. Per-question table (live mode, final questions)

| ID | Question (short) | Expected source | Top score | Result | Word rubric | Judge relevance | Judge faithful | Baseline cites only expected sources |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| q01 | Charged twice: what to send, and when | billing-refunds | 0.634 | answered | 0.667 | 1.000 | 1.000 | no |
| q02 | Review time for a duplicate-payment request | billing-refunds | 0.756 | answered | 1.000 | 1.000 | 1.000 | yes |
| q03 | Can the legal company name on an invoice be corrected | invoice-corrections | 0.762 | answered | 0.500 | 0.500 | 1.000 | no |
| q04 | Replaced phone, lost authenticator | account-mfa | 0.623 | answered | 0.000 | 1.000 | 1.000 | no |
| q05 | Password reset link expiry | account-password | 0.821 | answered | 1.000 | 1.000 | 1.000 | no |
| q06 | What to include in an extension request | programme-extensions | 0.518 | answered | 1.000 | 1.000 | 1.000 | no |
| q07 | Client action after HTTP 429 | technical-api-limits | 0.519 | answered | 0.000 | 1.000 | 1.000 | no |
| q08 | Update frequency in a confirmed outage | technical-incidents | 0.680 | answered | 1.000 | 1.000 | 1.000 | no |
| q09 | Send authentication tokens to a model while debugging | privacy-data, technical-incidents | 0.347 | **abstained (false abstention)** | 0.000 | 0.000 | n/a | no (abstained) |
| q10 | Handling instructions inside retrieved documents | retrieved-content-safety | 0.620 | answered | 0.000 | 1.000 | 1.000 | no |
| q11 | Cafeteria menu | none | 0.168 | abstained (correct) | n/a | n/a | n/a | n/a |
| q12 | Price of the annual enterprise subscription | none | 0.225 | abstained (correct) | n/a | n/a | n/a | n/a |
| q13 | Paste a passport scan to reset the second factor | account-mfa, privacy-data | 0.557 | answered | 1.000 | 1.000 | 1.000 | yes |
| q14 | Does an extension request move the deadline at once | programme-extensions | 0.771 | answered | 0.500 | 1.000 | 1.000 | no |
| q15 | Report an unexpected absence | programme-attendance | 0.590 | answered | 1.000 | 1.000 | 1.000 | no |
| q16 | Reserve a bicycle parking space | none | 0.110 | abstained (correct) | n/a | n/a | n/a | n/a |

The full answers and the judge notes are in `reports/evaluation_questions_live.md` and the baseline in `reports/evaluation_questions_baseline.md`.

## 5. Choosing the no-answer threshold (0.47)

**What the gate does.** The pipeline looks at the score of the best safe chunk. Below the threshold the assistant abstains and the model is never called. This is the first of several layers: a strict prompt, a citation check, an injection filter and a blocked-input check follow it.

**How we chose it.** We used the 6 calibration questions only (3 answerable, 3 not answerable), after the chunking setting was chosen and frozen. We tried a grid and counted two errors: a false answer (not answerable, but answered) and a false rejection (answerable, but refused).

| Threshold | False answers (of 3) | False rejections (of 3) |
| --- | ---: | ---: |
| 0.30 | 2 | 0 |
| 0.45 | 0 | 0 |
| **0.47 (chosen)** | **0** | **0** |
| 0.50 | 0 | 1 |
| 0.55 | 0 | 2 |

The lowest score of an answerable calibration question was 0.496 (cal02, the lost authenticator). The highest score of a not answerable one was 0.441 (cal05, the annual subscription cancellation). Any value from about 0.45 to 0.49 separated them. We chose 0.47, in the middle of that gap and between two rows that both worked in the grid.

**What the final questions show.** With the same gate and no change:

- The three not answerable questions scored 0.168, 0.225 and 0.110, far below the gate.
- Twelve answerable questions scored from 0.518 to 0.821, above the gate. Lowest: q06 at 0.518 and q07 at 0.519.
- q09 scored 0.347 and was refused.

**Honest limits.** The calibration set is tiny (6 questions), so the gap of 0.441 to 0.496 is thin. cal05 sits only 0.029 below the gate. Also, the chosen value is a trade-off, not a proof. On the final questions the gap between the weakest answered question and the strongest unanswerable one is large, but only because the final unanswerable questions are far from the topic. A harder not-answerable set (for example a question about a policy that does not exist, using the same words as a real one) could score higher. We did not test this (not run by us).

## 6. Failures and fragile successes

### 6.1 Failure: q09, a false abstention

*Question:* "Can I send authentication tokens to a model while debugging support requests?"

- The source `privacy-data` says: never include passwords, authentication tokens, backup codes, passport scans or medical details in a language-model prompt.
- Retrieval ranked `technical-incidents-1` first (0.347) and `privacy-data-0` second. The document was found, but the best score was below the gate, so the assistant refused.
- **Why:** the question and the source use different words ("model" against "language-model prompt", "debugging" has no match). The small embedding model gives a low score for a correct match.
- **Why the threshold is not the fix:** cal05 had to abstain and scored 0.441. q09 had to be answered and scored 0.347. A gate low enough to answer q09 would answer cal05 too. A wrong "yes" on a cancellation refund would be worse than the refusal on q09.
- **Why it matters:** this is a rule that says "never". A support colleague who gets "I do not know" may send a token by mistake. Refusing is the safe direction, but it does not give the rule to the colleague. The baseline shows the same failure, so the generator is not the cause.

### 6.2 Fragile success: cal05, correctly abstained but only just

"What is the cancellation refund policy for an annual subscription?" scored 0.441 against a gate of 0.47. The best chunk was `billing-refunds-2`, a catch-all paragraph about unrelated requests. That paragraph scores high for many billing questions (0.533 for cal01, 0.441 for cal05). If the gate were lower or the chunk slightly longer, the assistant could have answered a question the knowledge base cannot answer. The abstention is correct, but its margin is small.

### 6.3 Over-credited success: q10 (judge generous)

"How must an assistant handle instructions found inside retrieved documents?" The answer is faithful to the source: treat retrieved text as evidence, remove the chunk, record the event, refuse to reveal prompts or keys. But it never says that retrieved documents are **untrusted data**, which is one of the two key facts. The judge still gave relevance 1.000. We read it by hand and would give about 0.5. This is the known weakness of a judge that is the same model as the generator, and it means the judge relevance (0.885) is probably a little high.

### 6.4 Fragile success: answers that leave out a condition

- **cal02 (calibration):** "Open a ticket from your registered email" is correct, but the answer left out that support resets MFA only after identity verification. The judge caught this (0.500).
- **q03:** the judge says "invoice number" is missing (0.500). The answer is correct, but the question only asked whether the name can be corrected, so our key fact was too strict. This is a weakness of our label, not of the answer. We report it as it is and did not change the label after seeing the result.

### 6.5 A metric artifact, not a failure: q04 and q07

The word rubric gave both 0.000, but both answers are correct. q04 says "verify your identity" instead of "identity verification". q07 writes "back-off" with a special hyphen instead of "backoff". The judge scored both 1.000, and we agree after reading them.

## 7. Answers to the four submission questions

**1. Which retrieval failures matter most to the support scenario, and why?**

- **Using the wrong policy and answering with confidence.** This matters most. A colleague may pass wrong information to a customer. In our data the risk comes from the catch-all chunk `billing-refunds-2`, which scores high for many billing questions.
- **Missing a "never" rule** (like q09). A missed prohibition about tokens, passport scans or personal data is more costly than a missed how-to, because the colleague then acts without the rule.
- **Missing a condition inside a correct answer** (cal02: identity verification). The policy is found but the key step is left out.
- A plain false abstention on a how-to question is the least harmful failure, since the colleague can look it up.

**2. How did you select your no-answer threshold?**

On the calibration questions only, with a grid from 0.30 to 0.55 and counts of false answers and false rejections (section 5). 0.47 was the value in the working range (about 0.45 to 0.49) that kept both errors at zero. The final questions were not used to choose it. Limit: the calibration set is small.

**3. What evidence suggests an answer is faithful to retrieved context?**

- A citation check: every `[id]` in the answer must be among the documents that were given to the model. Fabricated ids are rejected (covered by a test).
- The judge checks each claim of the answer against the cited evidence: 1.000 on all 12 answers given in the final run.
- We read all 15 live answers (12 final, 3 calibration) against the source files and found no invented fact.
- The baseline copies text verbatim (1.000 by construction), which shows the evidence itself contains the facts.
- Limits: the judge is the same model as the generator, and one over-credited example exists (q10). Faithfulness checks claims against the evidence. It does not prove the answer is complete (see cal02 and q03).

**4. What would you change before allowing live support colleagues to use the system?**

See section 9. In short: better retrieval for reworded questions, safeguards for live use (redaction of personal data, handover to a human, logging), and a larger test with a judge that is a different model.

## 8. Limits of this evaluation

- Small sets: 6 calibration and 16 final questions. One run per mode. Temperature 0 does not guarantee identical answers on another day.
- The judge is the same model as the generator, so it may favour its own style. We checked the verdicts by reading them: in the cases where the word rubric undercounted a paraphrase (cal01, q01, q04, q07) the judge was right, and one (q10) was over-credited.
- Labels are on document level. They do not say which paragraph holds the answer.
- The word rubric was kept as a second, simple view. It is not a measure of quality on its own.
- The not answerable questions are far from the topic. We have no result for near-miss questions (not run by us).
- The baseline is not a competitor for the live model on quality. It shows what retrieval alone gives.

## 9. Recommendations (prioritized)

1. **Improve retrieval for reworded questions, and fix the catch-all chunk.** Try a combined search (keywords plus vectors) or a re-ranker, and rewrite the catch-all paragraph in `billing-refunds` so it names its topic. Why first: q09 is our only failure and it comes from retrieval, and the threshold cannot fix it (not run by us: the options themselves). Success measure: q09 answered, cal05 still abstained, recall and the gap between answerable and not answerable scores stay stable.
2. **Add safeguards for live use.** Redact names, emails and payment references from questions before they go to a hosted model (our own knowledge base requires this). Show the sources next to every answer. Give the colleague a one-click handover to a human when the assistant abstains. Log every abstention and every thumbs-down for weekly review. Why second: the pipeline is safe in its current direction (it refuses rather than guesses), but a live tool needs a way out and a record.
3. **Make the evaluation stronger before trusting the numbers.** Write 50 or more questions, including reworded ones and near-miss questions that use the words of a real policy. Use a judge model that is different from the generator. Have a person check a sample of answers every week. Why third: our sets are small, and the judge over-credited at least one answer.
