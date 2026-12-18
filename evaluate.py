"""Evaluate retrieval hit-rate, answer faithfulness and refusal of unanswerable questions.

Progress is checkpointed after every question to eval_checkpoint.jsonl, so a run that
stops (rate limit, network, Ctrl+C) resumes where it left off. Checkpointed results
are only reused when the code, data, prompts and question are unchanged.
results.md is rewritten only after every question has been evaluated successfully.

    python evaluate.py            # run / resume
    python evaluate.py --restart  # discard the checkpoint and start over
"""
import datetime, hashlib, json, os, re, sys, time, unicodedata

import groq
import search
from answer import (answer, ask_model, build_context, DailyLimitError,
                    EmptyResponseError, MODEL)

QUESTIONS_FILE = "questions.json"
CHECKPOINT_FILE = "eval_checkpoint.jsonl"
RESULTS_FILE = "results.md"

JUDGE_PROMPT = """You are checking whether an answer is faithful to its context.

Context:
{context}

Question: {question}
Answer: {answer}

Check every factual claim in the answer against the context. A claim is supported only if the context states it or it follows directly from the context; outside knowledge does not count.
List any unsupported claims (or write "none"), then end with a final line that is exactly "VERDICT: YES" if every claim is supported, or "VERDICT: NO" otherwise."""


def normalize(text):
    # the model writes e.g. "14\u202fJuly", "Chandrayaan\u20113", "don\u2019t"
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text).replace("\u2019", "'")
    return re.sub(r"\s+", " ", text).lower()


def is_refusal(text):
    t = normalize(text)
    return "i don't know" in t or "i do not know" in t


def parse_verdict(text):
    """True / False, or None if the judge's reply can't be read."""
    found = re.findall(r"verdict\W*(yes|no)\b", text.lower())
    if found:
        return found[-1] == "yes"
    bare = re.sub(r"[^a-z]", "", text.lower())
    return {"yes": True, "no": False}.get(bare)


def file_hash(*paths):
    h = hashlib.sha256()
    for p in paths:
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()


# Anything that can change a result is part of the fingerprint: the answer and
# retrieval code, the chunked documents, the judge prompt and the model.
CONFIG_HASH = hashlib.sha256("\n".join([
    MODEL, JUDGE_PROMPT, search.MODE, search.MODEL_NAME,
    file_hash("answer.py", "search.py"), *search.texts]).encode()).hexdigest()


def fingerprint(q):
    return hashlib.sha256((CONFIG_HASH + json.dumps(q, sort_keys=True)).encode()).hexdigest()


def load_checkpoint():
    done = {}
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    done[rec["fingerprint"]] = rec
    return done


def save_record(rec):
    with open(CHECKPOINT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def evaluate_one(q):
    info = {}
    text, hits = answer(q["question"], info=info)
    refused = is_refusal(text)
    rec = {
        "question": q["question"], "doc": q["doc"], "answerable": q["doc"] is not None,
        "answer": text, "refused": refused,
        "retrieved_docs": [c["doc"] for c in hits],
        "retrieval_ms": round(1000 * info["retrieval_s"], 1),
        "answer_cached": info["cached"], "answer_latency_s": round(info["latency_s"], 3),
        "answer_tokens": [info.get("prompt_tokens"), info.get("completion_tokens")],
        "found": None, "evidence_in_answer": None,
        "faithful": None, "judge_reply": None,
        "judge_cached": None, "judge_latency_s": None, "judge_tokens": None,
    }
    if rec["answerable"]:
        ev = normalize(q["evidence"])
        rec["found"] = any(c["doc"] == q["doc"] and ev in normalize(c["text"]) for c in hits)
        if not refused:
            rec["evidence_in_answer"] = ev in normalize(text)
    # Judge every non-refusal answer (including hallucinated answers to unanswerable
    # questions) against exactly the context the answer was generated from.
    if not refused:
        jinfo = {}
        reply = ask_model(JUDGE_PROMPT.format(context=build_context(hits),
                                              question=q["question"], answer=text), info=jinfo)
        rec.update(judge_reply=reply, faithful=parse_verdict(reply),
                   judge_cached=jinfo["cached"], judge_latency_s=round(jinfo["latency_s"], 3),
                   judge_tokens=[jinfo.get("prompt_tokens"), jinfo.get("completion_tokens")])
    return rec


def pct(xs):
    xs = [x for x in xs if x is not None]
    return f"{100 * sum(xs) / len(xs):.1f}% ({sum(xs)}/{len(xs)})" if xs else "n/a"


def stats(values):
    v = sorted(values)
    if not v:
        return "n/a", "n/a", "n/a", 0
    p95 = v[min(len(v) - 1, max(0, round(0.95 * len(v)) - 1))]
    return f"{sum(v) / len(v):.2f}", f"{v[len(v) // 2]:.2f}", f"{p95:.2f}", len(v)


def cell(x):
    return "" if x is None else str(x).replace("|", "\\|").replace("\n", " ")


def build_report(records):
    ans = [r for r in records if r["answerable"]]
    una = [r for r in records if not r["answerable"]]
    judged = [r for r in records if not r["refused"]]
    unreadable = [r for r in judged if r["faithful"] is None]
    retr = [r["retrieval_ms"] for r in records]
    gen = [r["answer_latency_s"] for r in records if not r["answer_cached"]]
    jud = [r["judge_latency_s"] for r in judged if r["judge_cached"] is False]
    toks = [t for r in records for t in (r["answer_tokens"], r["judge_tokens"] or [None])
            if t and t[0] is not None]

    lines = [
        "# RAG evaluation results", "",
        f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M}. "
        f"Model `{MODEL}` (temperature 0), retrieval `{search.MODE}` "
        f"(BM25 + `{search.MODEL_NAME}`, RRF k=60), top-5 of {len(search.chunks)} chunks "
        f"({search.CHUNK_WORDS} words, {search.OVERLAP} overlap).", "",
        f"**Questions evaluated: {len(records)}** ({len(ans)} answerable, {len(una)} unanswerable). "
        f"API failures: 0. Uncached LLM requests: {len(gen) + len(jud)} "
        f"(replies reused from cache: {len(records) - len(gen) + len(judged) - len(jud)}).", "",
        "| Metric | Score |", "|---|---|",
        f"| Retrieval hit-rate (top 5) | {pct([r['found'] for r in ans])} |",
        f"| Faithfulness (answers fully supported by retrieved context) | {pct([r['faithful'] for r in judged])} |",
        f"| Unanswerable questions refused | {pct([r['refused'] for r in una])} |",
        f"| Answerable questions wrongly refused | {pct([r['refused'] for r in ans])} |",
        f"| Answer contains expected evidence (string match, informational) | "
        f"{pct([r['evidence_in_answer'] for r in ans])} |",
    ]
    if unreadable:
        lines.append(f"| Judge replies that could not be parsed (excluded above) | {len(unreadable)} |")
    lines += ["", "| Latency | mean | median | p95 | n |", "|---|---|---|---|---|"]
    for name, vals in [("Retrieval (ms)", retr), ("Answer generation, uncached (s)", gen),
                       ("Faithfulness judge, uncached (s)", jud)]:
        lines.append(f"| {name} | " + " | ".join(str(s) for s in stats(vals)) + " |")
    if toks:
        lines += ["", f"Tokens for the {len(toks)} uncached LLM calls: "
                  f"{sum(t[0] for t in toks)} prompt + {sum(t[1] for t in toks)} completion "
                  "(completion includes the model's reasoning tokens). Cached replies cost nothing."]
    lines += ["", "## Per question", "",
              "| # | Question | Expected doc | Retrieved | Refused | Faithful | Answer |",
              "|---|---|---|---|---|---|---|"]
    for n, r in enumerate(records, 1):
        lines.append(f"| {n} | {cell(r['question'])} | {cell(r['doc']) or '(unanswerable)'} | "
                     f"{'' if r['found'] is None else r['found']} | {r['refused']} | "
                     f"{cell(r['faithful'])} | {cell(r['answer'])} |")
    flagged = [r for r in judged if r["faithful"] is not True]
    if flagged:
        lines += ["", "## Judge notes for answers not marked faithful", ""]
        for r in flagged:
            lines.append(f"- **{r['question']}**: {cell(r['judge_reply'])}")
    lines += ["", "Method: an answer counts as a refusal if it says \"I don't know\". "
              "Faithfulness is judged by the same LLM, given the exact context the answer was "
              "generated from, for every non-refusal answer. Retrieval hit means a top-5 chunk "
              "from the expected document contains the expected evidence string."]
    return "\n".join(lines) + "\n"


def main():
    # model output contains e.g. narrow no-break spaces; don't crash on cp1252 consoles
    sys.stdout.reconfigure(errors="replace")
    if "--restart" in sys.argv and os.path.exists(CHECKPOINT_FILE):
        os.remove(CHECKPOINT_FILE)
    questions = json.load(open(QUESTIONS_FILE, encoding="utf-8"))
    done = load_checkpoint()
    records, failed, stopped = [], [], None
    reused = calls = 0

    for n, q in enumerate(questions, 1):
        fp = fingerprint(q)
        if fp in done:
            records.append(done[fp])
            reused += 1
            continue
        print(f"{n}/{len(questions)} {q['question']}", flush=True)
        try:
            rec = evaluate_one(q)
        except DailyLimitError as e:
            stopped = str(e)
            break
        except (groq.APIError, EmptyResponseError) as e:
            # an API failure is not an evaluation failure: record it apart, retry next run
            failed.append((q["question"], f"{type(e).__name__}: {e}"))
            print(f"  API error, will retry on the next run: {type(e).__name__}")
            continue
        calls += (not rec["answer_cached"]) + (rec["judge_cached"] is False)
        rec["fingerprint"] = fp
        save_record(rec)
        records.append(rec)
        print(f"  refused={rec['refused']} found={rec['found']} faithful={rec['faithful']}")

    print(f"\nEvaluated {len(records)}/{len(questions)} questions "
          f"({reused} from checkpoint, {calls} LLM requests this run).")
    if stopped or failed or len(records) < len(questions):
        if stopped:
            print(f"Stopped early: {stopped}")
        for question, err in failed:
            print(f"API failure: {question} -> {err}")
        print(f"Progress is saved in {CHECKPOINT_FILE}; run again to resume. "
              f"{RESULTS_FILE} was NOT updated because the evaluation is incomplete.")
        sys.exit(1)

    report = build_report(records)
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
