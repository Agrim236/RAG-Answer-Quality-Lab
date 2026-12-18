# RAG Answer Quality Lab

A small retrieval-augmented QA system over 24 Wikipedia articles about the Indian space programme (ISRO, Chandrayaan, PSLV and others), with an evaluation harness. The harness measures retrieval hit-rate, answer faithfulness and refusal behaviour.

## How it works

**Retrieval** ([search.py](search.py))
- Each document is split into 150-word chunks with a 30-word overlap, giving **596 chunks**. The document title is prepended to each chunk.
- **Hybrid search** combines BM25 keyword search (`rank-bm25`, with a stopword list and hyphen-aware tokens) and dense vectors from `all-MiniLM-L6-v2` (cosine similarity).
- The two rankings are merged with **Reciprocal Rank Fusion (k=60)**, and the **top 5** chunks are returned.
- Chunk embeddings are cached in `.cache/`, keyed by a hash of the model and the chunk texts.

**Answering** ([answer.py](answer.py))
- Retrieved chunks are passed to `openai/gpt-oss-20b` on Groq at temperature 0.
- The prompt says to answer only from the context and to say "I don't know" otherwise.
- Replies are cached in `cache.json`, keyed by a hash of the model and prompt. Rate limits are handled by reading Groq's rate-limit headers, with backoff.

**Evaluation** ([evaluate.py](evaluate.py)) runs the 29 questions in [questions.json](questions.json): 24 answerable, each with an expected document and an evidence string, and 5 unanswerable. It reports:
- **Retrieval hit-rate:** a top-5 chunk comes from the expected document and contains the evidence string.
- **Faithfulness:** every answer that is not a refusal is checked by the same LLM, acting as a judge, against the exact context the answer was generated from.
- **Refusal rates:** for unanswerable questions (higher is better) and for answerable ones (lower is better).

Progress is checkpointed after each question, so an interrupted run resumes where it stopped.

## Setup

Requires Python 3.10+ (developed on 3.12).

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # Windows: copy .env.example .env
# then edit .env and set GROQ_API_KEY
```

| Variable | Used by | Notes |
|---|---|---|
| `GROQ_API_KEY` | `answer.py`, `evaluate.py` | Free key at console.groq.com. `get_docs.py`, `search.py` and `debug.py` need no key. |

The first run downloads `all-MiniLM-L6-v2` (~90 MB) from Hugging Face. Later runs load it from the local cache.

## Run

```bash
python get_docs.py      # fetch the 24 articles into data/ (skips files that already exist; data/ is in the repo)
python debug.py         # sanity check: file/chunk counts and retrieval for two known questions
python search.py        # interactive: show the top-5 chunks for a question
python answer.py        # interactive: ask a question, get an answer with sources
python evaluate.py      # run or resume the evaluation and write results.md
python evaluate.py --restart   # discard the checkpoint and evaluate from scratch
```

`results.md` is only rewritten after all 29 questions have been evaluated without API errors. If the run hits Groq's daily quota, it stops cleanly and resumes on the next run.

## Results

Full per-question table and judge notes: [results.md](results.md). Short analysis of the misses: [WRITEUP.md](WRITEUP.md).

| Metric (29 questions: 24 answerable, 5 unanswerable) | Score |
|---|---|
| Retrieval hit-rate (top 5) | **91.7%** (22/24) |
| Faithfulness (answers fully supported by the retrieved context) | **95.5%** (21/22) |
| Unanswerable questions refused | **100%** (5/5) |
| Answerable questions wrongly refused | **8.3%** (2/24) |

Median latency: 53 ms retrieval and 0.57 s generation (uncached).

## Repository artifacts and secrets

- **`data/`**: the 24 source articles, committed so that results can be reproduced even if Wikipedia changes.
- **`results.md`**: output of the last full evaluation run.
- **`cache.json`**: cached LLM replies (answers and judge verdicts). **`eval_checkpoint.jsonl`**: per-question evaluation records. With both present, `python evaluate.py` reproduces `results.md` without any API calls. Both are listed in `.gitignore` because they are generated. They contain no credentials, only model text keyed by SHA-256 hashes. To publish them, run `git add -f cache.json eval_checkpoint.jsonl`.
- **No secrets are committed.** `.env` is gitignored, and only `.env.example` (a placeholder) is tracked. A scan of the project, excluding `.env` and `.venv/`, found no API keys. `.venv/`, `__pycache__/` and `.cache/` are also ignored.
