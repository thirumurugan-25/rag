# Results log

Embedding model: all-MiniLM-L6-v2. LLM: gemini-3.5-flash-lite. Chunks: 80 words, 20 overlap, top 3.
Test sets: "13+10" = 13 answerable and 10 out-of-scope questions; "19+10" = the same plus 6 messy, real-world phrasings (eval_questions.json), on machine-learning study notes.

| Version | Change | Test set | Retrieval hit rate | Out-of-scope refused (whole system) |
|---|---|---|---|---|
| v1 | Baseline: vector search, score cutoff 0.30 | 13+10 | 85% (11/13) | 10/10 (7 by cutoff, 3 by Gemini) |
| v2 | Score cutoff lowered to 0.20 | 13+10 | 100% (13/13) | 10/10 (5 by cutoff, 5 by Gemini) |
| v2 | Same, on the harder set | 19+10 | 95% (18/19) | 10/10 |
| v3 | Hybrid: BM25 + vectors merged with RRF, gate = vector >= 0.20 OR all question keywords present | 19+10 | 100% (19/19) | 10/10 (5 by gate, 5 by Gemini) |

Findings:
- Vector similarity scores of related-but-missing questions (0.37-0.47) overlap with correct questions (0.27-0.69), so no single cutoff separates them. A second layer (the prompt telling Gemini to refuse) is needed.
- "what is k means" failed with vectors alone (score 0.19, just under the cutoff) but is found by keywords. Raw BM25 scores can't be used as a gate (an out-of-scope question scored 2.92), so the gate uses keyword coverage instead, which does not depend on collection size.
- BM25 alone is weak on typos ("explain overfiting" scored 0.00); vectors handle them. That is why the two are combined.

Caveats:
- The keyword rule was designed after seeing the "k means" failure, so v3's gain on this test set is optimistic. The claim supported is: fixed the known failure without new failures on 29 questions.
- Hit rate counts the right chunk anywhere in the top 3 and does not measure ranking quality.
- Test sets are small and were written by the developer on one document.uvicorn api:app

## Ranking quality (19 answerable questions, top 3 chunks)

| Mode | Hit@3 | Hit@1 | MRR |
|---|---|---|---|
| Vector only | 95% (18/19) | 74% (14/19) | 0.82 |
| Hybrid (v3) | 100% (19/19) | 89% (17/19) | 0.95 |

- Hybrid moved the right chunk to first place for 5 questions that vector-only ranked 2nd, 3rd or missed, but pushed 2 questions ("common train test split", "precision vs recall") from 1st to 2nd. Net +3 at rank 1.
- Decision: no re-ranker. All right chunks are already in the top 3 passed to Gemini, and a re-ranker would add a second model (memory and latency) on an 8 GB machine. Revisit if larger documents show the right chunk outside the top 3.
- Caveats: small test set written by the developer; the fusion constant (60) was not tuned.

## Second document: DBMS notes (PDF, 3 pages, 18 chunks)

Test set: eval_dbms.json, 20 answerable + 10 out-of-scope questions. Both documents (ML notes and DBMS PDF) were in the index at the same time. This was the first test not tuned against.

| Mode | Hit@3 | Hit@1 | MRR | Out-of-scope stopped by gate |
|---|---|---|---|---|
| Vector only | 100% (20/20) | 85% (17/20) | 0.93 | 3/10 |
| Hybrid | 100% (20/20) | 85% (17/20) | 0.93 | 4/10 |

Whole system (hybrid + Gemini): 10/10 out-of-scope questions refused (4 by the gate, 6 by Gemini).

- Retrieval is strong on an unseen document, including messy phrasings and a mixed index.
- The ranking gain of hybrid search on the ML notes (Hit@1 74% to 89%) did not repeat here: the two modes tie. Hybrid was neutral or better on both documents, never worse, so no general improvement is claimed.
- The score gate only stops clearly unrelated questions. Related-but-missing topics (CAP theorem, sharding, MongoDB...) pass the gate and rely on Gemini's refusal, which handled all 6.
- Caveats: the PDF and DBMS test set were not tuned against, so retrieval, ranking, and out-of-scope detection results may not generalize to other documents.

## Answer correctness (DBMS PDF, eval_answers.json)

13 single-fact questions, each answer checked for required words, plus one trap question checking that no outside facts were added (SQL Server, SQLite, etc.).

Result: 13/13 passed; the answers were also read manually and were correct and cited.

- Caveats: all questions are single-passage lookups, so this does not test combining several passages, unclear questions, or facts the document lacks. Questions and document were written by the same author. Word-matching is a crude check, so answers were also read by hand.

## v4: keyword-coverage condition in hybrid search

Problem found in real use: the typo "compare different types of joints" was refused by the app. Traced with debug_search.py: keyword (BM25) votes from chunks that matched only generic words ("different", "types") pushed the correct chunks out of the top 3. Added the failing questions to eval_dbms.json, then fixed it: a chunk only gets a keyword vote if it contains at least half of the question's keywords (MIN_KEYWORD_COVERAGE = 0.5, chosen after seeing the failure, not tuned).

Both test sets, hybrid vs vector-only, measured in the same run on the same two-document index:

| Test set | Mode | Hit@3 | Hit@1 | MRR |
|---|---|---|---|---|
| DBMS (22 answerable) | Vector only | 100% | 86% | 0.93 |
| DBMS (22 answerable) | Hybrid v4 | 100% | 91% | 0.95 |
| ML notes (19 answerable) | Vector only | 95% | 74% | 0.82 |
| ML notes (19 answerable) | Hybrid v4 | 100% | 89% | 0.94 |

- Hybrid v4 was at least as good as vector-only on both documents. The fix was neutral on the ML set and fixed the DBMS failure.
- Lessons: a test set only catches the problems someone thought of, so real failures get added to it. Adding the PDF changed the index and shifted the ML numbers slightly (MRR 0.95 to 0.94), so comparisons must be made in the same run on the same index. A fix must be verified to actually be running before it is judged.
- In the app, the answer to the join question listed all five join types, but the INNER JOIN definition had been cut by a chunk boundary and Gemini said it was "implied". Fixed-size chunks ignore sentence boundaries; sentence-aware chunking is a candidate improvement.    
Add-Content -Encoding ascii RESULTS.md @'


## v5: relevance-gate cutoff lowered from 0.20 to 0.10

Problem found by testing a new, real document (an internship offer letter PDF, 12 chunks): "What happens in week 6?" was refused by the gate, although the answer was in the document. The right chunk scored 0.15 and the cutoff was 0.20.

Measured with gate_scores.py on all three documents (best-chunk vector score):

| Question type | Scores seen |
|---|---|
| Correct questions (lowest) | 0.15 to 0.28 ("week 6" 0.15, "what is k means" 0.19) |
| Related but not in the document (highest) | up to 0.52 ("How does database sharding work?") |
| Completely unrelated | 0.07 to 0.09 (biryani, capital of France) |

Correct and related-but-missing questions overlap, so no cutoff can separate them; that job stays with Gemini's refusal. The gate can only block clearly unrelated questions, so it was lowered to 0.10 (between the unrelatedSSS
Add-Content -Encoding ascii RESULTS.md @'


## v6: tables read row by row (pdfplumber); re-ranker tried and rejected

Problem found by testing a real PDF (a 2-page Q-Learning vs SARSA comparison, 9 chunks): "When should you use SARSA instead of Q-Learning?" was refused although the answer was in the document, and "What is the difference between Q-Learning and SARSA?" got an incomplete answer. The answers were in a comparison table. The PDF reader (pypdf) flattened the table so cells from different columns were mixed in one line, and the chunk holding the answer ranked 8th of 9, outside the top 3. Gemini refused correctly instead of inventing an answer.

Experiment 1, rejected: a cross-encoder re-ranker (ms-marco-MiniLM-L-6-v2) re-scoring 15 candidates. The answer chunk moved from 8th to 9th for one question and from 2nd to 3rd for the other, so it did not help. Cost was about 26 s for the first load (download), 2 s for later loads and 0.25 s to score 15 chunks. The cause was the extracted text, not the ranking, so the re-ranker was not adopted.

Change adopted: PDFs are read with pdfplumber. Each table is read as rows and every row becomes one sentence that names its columns, for example "Ideal Use Case - Q-Learning: When asymptotic optimality is required; SARSA: When training safety is paramount (e.g., physical robotics)." The table area is removed from the page text to avoid duplicates, and if pdfplumber fails the old pypdf reader is used. 4 unit tests cover the row-to-sentence function.

Hybrid mode, same four documents in the index, before and after re-reading the two PDFs that contain tables:

| Set | Before (Hit@3 / Hit@1 / MRR) | After |
|---|---|---|
| DBMS (22 questions) | 100% / 86% / 0.93 | 100% / 86% / 0.93 |
| ML notes (19) | 100% / 89% / 0.94 | 100% / 89% / 0.94 |
| Offer letter (5, has a table) | 100% / 80% / 0.87 | 100% / 100% / 1.00 |
| SARSA comparison (7, has a table) | 86% / 71% / 0.79 | 100% / 71% / 0.86 |
| All 53 questions | 98% (52/53) / 85% (45/53) / about 0.91 | 100% (53/53) / 87% (46/53) / about 0.93 |

(The all-questions MRR is a weighted average of the rounded per-set values.)

- Whole-system refusal after the change: SARSA set 2/2 (both by Gemini), offer letter 4/4 (2 by the gate, 2 by Gemini).
- In the real app both questions are now answered correctly, and the second lists all five rows of the table.
- On the SARSA set vector-only ranks the right chunk first more often than hybrid (86% against 71%, one question out of 7). Hybrid is not better on every set. Nothing was tuned in response.
- Caveats: only two documents contain tables, both with visible cell borders; scanned tables, tables without borders and complex merged cells were not tested. The SARSA test set was written after seeing the failure. Sets are small and written by the developer. Some PDF bullet symbols appear as "(cid:127)" in chunk text (cosmetic).
'@