import hashlib, json, os, random, re, time

try:
    # Use the Windows certificate store, so HTTPS works behind antivirus TLS
    # scanning (e.g. Avast) without turning verification off.
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from groq import (Groq, RateLimitError, APIConnectionError, APITimeoutError,
                  InternalServerError)
from search import search
from dotenv import load_dotenv
load_dotenv()

client = Groq(max_retries=0, timeout=60)   # we handle retries ourselves
MODEL = "openai/gpt-oss-20b"
CACHE_FILE = "cache.json"

MAX_WAIT = 90          # s. Per-minute limits reset well within this; a longer
                       # Retry-After means the daily quota is used up.
MIN_INTERVAL = 1.0     # s between requests, so bursts never hit the request limit
OUTPUT_RESERVE = 1500  # tokens kept free for reasoning + answer when throttling


class DailyLimitError(RuntimeError):
    """The API quota will not recover soon; stop and resume later."""


class EmptyResponseError(RuntimeError):
    """The model returned no answer text (retryable)."""


cache = {}
if os.path.exists(CACHE_FILE):
    with open(CACHE_FILE, encoding="utf-8") as f:
        cache = json.load(f)


def _save_cache():
    # write to a temp file and swap it in, so a crash can never corrupt the cache
    tmp = CACHE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    os.replace(tmp, CACHE_FILE)


def _seconds(value):
    """Parse Groq durations such as '2', '922ms', '7.66s', '1m2.5s', '11h16m48s'."""
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        pass
    units = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}
    parts = re.findall(r"([\d.]+)(ms|h|m|s)", value)
    return sum(float(n) * units[u] for n, u in parts) if parts else None


# What Groq's x-ratelimit-* headers told us after the last request.
_limits = {"tokens_left": None, "tokens_reset_at": 0.0, "requests_left": None,
           "requests_reset_s": None, "last_call": 0.0}


def _update_limits(headers):
    now = time.time()
    if headers.get("x-ratelimit-remaining-tokens") is not None:
        _limits["tokens_left"] = int(headers["x-ratelimit-remaining-tokens"])
        _limits["tokens_reset_at"] = now + (_seconds(headers.get("x-ratelimit-reset-tokens")) or 0)
    if headers.get("x-ratelimit-remaining-requests") is not None:
        _limits["requests_left"] = int(headers["x-ratelimit-remaining-requests"])
        _limits["requests_reset_s"] = _seconds(headers.get("x-ratelimit-reset-requests"))


def _throttle(prompt):
    """Wait before a request instead of letting it fail with a 429."""
    if _limits["requests_left"] == 0:
        raise DailyLimitError(f"daily request quota used up; resets in "
                              f"{_limits['requests_reset_s'] or 0:.0f}s")
    needed = len(prompt) // 3 + OUTPUT_RESERVE   # rough token estimate
    now = time.time()
    if (_limits["tokens_left"] is not None and _limits["tokens_left"] < needed
            and _limits["tokens_reset_at"] > now):
        wait = _limits["tokens_reset_at"] - now + 0.5
        print(f"  throttling {wait:.1f}s for the per-minute token limit")
        time.sleep(wait)
    gap = MIN_INTERVAL - (time.time() - _limits["last_call"])
    if gap > 0:
        time.sleep(gap)


def _backoff(attempt):
    # exponential backoff with jitter: 1-2s, 2-4s, 4-8s, ... capped at 60s
    base = min(60, 2 ** attempt)
    return base / 2 + random.uniform(0, base / 2) + 0.5


def ask_model(prompt, attempts=6, info=None):
    """Return the model's reply, from cache when possible.

    `info`, if given, is filled with: cached, latency_s, prompt_tokens, completion_tokens.
    Raises DailyLimitError when the quota will not recover soon; other API errors
    are raised after `attempts` tries. Failed requests are never cached.
    """
    info = {} if info is None else info
    key = hashlib.sha256(f"{MODEL}\n{prompt}".encode()).hexdigest()
    if key in cache:
        info.update(cached=True, latency_s=0.0)
        return cache[key]

    for attempt in range(attempts):
        _throttle(prompt)
        _limits["last_call"] = time.time()
        start = time.perf_counter()
        try:
            raw = client.chat.completions.with_raw_response.create(
                model=MODEL, temperature=0,
                messages=[{"role": "user", "content": prompt}])
            _update_limits(raw.headers)
            reply = raw.parse()
            text = (reply.choices[0].message.content or "").strip()
            if not text:
                raise EmptyResponseError("model returned an empty answer")
            info.update(cached=False, latency_s=time.perf_counter() - start,
                        prompt_tokens=reply.usage.prompt_tokens,
                        completion_tokens=reply.usage.completion_tokens)
            break
        except RateLimitError as e:
            _update_limits(e.response.headers)
            wait = (_seconds(e.response.headers.get("retry-after"))
                    or _seconds(e.response.headers.get("x-ratelimit-reset-tokens"))
                    or _backoff(attempt))
            if wait > MAX_WAIT:
                raise DailyLimitError(f"rate limited for {wait:.0f}s "
                                      "(daily quota likely used up)") from e
            if attempt == attempts - 1:
                raise
            wait += random.uniform(0.5, 1.5)
            print(f"  rate limited, waiting {wait:.1f}s (attempt {attempt + 1}/{attempts})")
            time.sleep(wait)
        except (APIConnectionError, APITimeoutError, InternalServerError,
                EmptyResponseError) as e:
            if attempt == attempts - 1:
                raise
            wait = _backoff(attempt)
            print(f"  {type(e).__name__}, retrying in {wait:.1f}s "
                  f"(attempt {attempt + 1}/{attempts})")
            time.sleep(wait)

    cache[key] = text
    _save_cache()
    return text


def build_context(hits):
    return "\n\n".join(f"[{c['doc']}] {c['text']}" for c in hits)


def answer(question, info=None):
    """Return (answer_text, retrieved_chunks).

    `info`, if given, is filled with retrieval_s plus the ask_model() fields.
    """
    info = {} if info is None else info
    start = time.perf_counter()
    hits = search(question)
    info["retrieval_s"] = time.perf_counter() - start
    context = build_context(hits)
    prompt = f"""Answer using only the context, in one or two sentences.
If the answer is not in the context, say "I don't know".

Context:
{context}

Question: {question}"""
    return ask_model(prompt, info=info), hits


if __name__ == "__main__":
    while True:
        question = input("\nQuestion (or press Enter to quit): ")
        if not question:
            break
        text, hits = answer(question)
        print(text)
        print("Sources:", ", ".join(sorted({c["doc"] for c in hits})))
