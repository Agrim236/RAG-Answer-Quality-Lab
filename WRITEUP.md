# RAG Answer Quality Lab: Write-up

## Setup and results

The corpus is 24 Wikipedia articles on the Indian space programme, split into 596 chunks of 150 words with a 30-word overlap. Retrieval is hybrid: BM25 and `all-MiniLM-L6-v2` rankings merged with Reciprocal Rank Fusion (k=60), keeping the top 5 chunks. Answers come from `openai/gpt-oss-20b` (Groq, temperature 0), which is told to say "I don't know" when the context lacks the answer. The same model, acting as a judge, checks each answer against the exact context it was given. The test set has 29 questions: 24 answerable, each with an expected document and an evidence string, and 5 unanswerable.

| Retrieval hit@5 | Faithfulness | Unanswerable refused | Answerable wrongly refused |
|---|---|---|---|
| 91.7% (22/24) | 95.5% (21/22) | 100% (5/5) | 8.3% (2/24) |

## Failure analysis

**Q15 and Q16: retrieval misses that became wrong refusals.** The questions were "In which year was ISRO formed?" and "Where is ISRO's headquarters?". Both answers are in the opening chunk of *Indian Space Research Organisation.txt*: "headquartered in Bengaluru" is the document's 16th word, and "renamed as ISRO in 1969" is the 145th. The top 5 did include ISRO chunks, but not this one, so the model correctly said "I don't know". The rankings show what went wrong:

| Question | Dense rank | BM25 rank | Fused (RRF) rank |
|---|---|---|---|
| Q15 (formed) | 4 | 52 | 8 |
| Q16 (headquarters) | 4 | 222 | 29 |

The vector retriever found the answer chunk, but BM25 buried it, and RRF gives both lists equal weight, so the fused rank fell below 5. Two things hurt BM25:
1. **Entity dilution.** The ISRO article is the largest document (9,012 words, 75 of the 596 chunks). Nearly every chunk contains "ISRO", so that query term barely separates chunks.
2. **Word-form mismatch.** The tokenizer does no stemming, so "headquarters" does not match "headquartered". BM25 instead favoured a chunk about the "Integrated Defence Staff headquarters". "Formed" does not appear near the answer at all, which says "renamed".

The 150-word chunks matter less here: the right chunk existed, it just ranked too low.

**Q24: faithfulness failure.** The question was "Which satellite did SLV-3 place in orbit?". The model answered, "SLV-3 successfully placed the Rohini satellite into low-Earth orbit." The retrieved context only says SLV-3 was designed to be *capable of* launching a 40 kg Rohini satellite. Separately, it says "the first successful launch took place on 18 July 1980" without naming a payload. The answer is true in the real world (the payload was Rohini RS-1). But it joins two statements from the context into a claim the context never makes, and the judge correctly flagged it. Q24 also explains the one-point gap between the retrieval hit-rate and faithfulness: retrieval matched the word "Rohini", but the context did not support the claim.

**Refusal calibration.** All 5 unanswerable questions were refused, and every wrong refusal (2 of 24) came from a retrieval miss, not from the model ignoring good context. The cost of this conservatism is recall: the system says "I don't know" rather than guess when retrieval misses. That is the right trade-off, so the fix belongs in retrieval.

## Low-effort fixes

1. **Fix the BM25 side.** Add light stemming to `tokenize()` (for example a Porter stemmer, or a simple suffix strip), and boost each document's first chunk, where an article's defining facts sit. Alternatively, weight the dense ranking higher in RRF. In a retrieval-only check, dense search alone found 23/24 at top-5.
2. **Retrieve more, then rerank.** Fetch the top 10–20 and rerank to 5 with a cross-encoder (for example `ms-marco-MiniLM-L-6-v2`). Dense search finds all 24/24 at top-10, so a reranker has the answer to work with. Hybrid at top-10 still misses Q16.
3. **Tighter grounding.** Tell the generator to "state only what the context says explicitly; if the context only describes a capability or plan, say so". Also have the judge flag claims that combine separate sentences into a new fact. Both changes target Q24-type errors.

*The retrieval-only figures above (23/24, 24/24) come from re-running `search()` with other settings. End-to-end metrics for these fixes have not been measured.*
