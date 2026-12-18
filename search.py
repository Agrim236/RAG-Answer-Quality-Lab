import glob, hashlib, os, re
import numpy as np
from rank_bm25 import BM25Okapi

try:
    # Use the Windows certificate store, so HTTPS works behind antivirus TLS
    # scanning (e.g. Avast) without turning verification off.
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from sentence_transformers import SentenceTransformer

MODE = "hybrid"   # "bm25", "vector" or "hybrid"
MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_WORDS, OVERLAP = 150, 30
EMBED_CACHE_DIR = ".cache"

STOP = set("a an and are as at be by did do does for from how in is it of on or "
           "the to was were what when where which who why with".split())

def tokenize(text):
    tokens = []
    for word in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()):
        if word in STOP:
            continue
        tokens.append(word)
        if "-" in word:
            tokens += word.split("-")
    return tokens

# cut every document into pieces of 150 words, overlapping by 30
chunks = []
for path in sorted(glob.glob("data/*.txt")):
    title = os.path.basename(path)[:-4]
    with open(path, encoding="utf-8") as f:
        words = f.read().split()
    for start in range(0, len(words), CHUNK_WORDS - OVERLAP):
        chunks.append({"doc": title, "text": " ".join(words[start:start + CHUNK_WORDS])})
        if start + CHUNK_WORDS >= len(words):
            break   # this chunk reached the end; another would only repeat its tail

texts = [c["doc"] + ". " + c["text"] for c in chunks]
bm25 = BM25Okapi([tokenize(t) for t in texts])

def load_model():
    # Load from the local Hugging Face cache first (no network, no re-download);
    # only download if the model has never been fetched on this machine.
    try:
        return SentenceTransformer(MODEL_NAME, local_files_only=True)
    except OSError:
        print(f"{MODEL_NAME} not in local cache, downloading once...")
        return SentenceTransformer(MODEL_NAME)

def load_vectors():
    # Chunk embeddings only change when the documents, chunking or model change,
    # so cache them on disk under a hash of exactly those inputs.
    digest = hashlib.sha256("\n".join([MODEL_NAME, *texts]).encode()).hexdigest()[:16]
    path = os.path.join(EMBED_CACHE_DIR, f"vectors-{digest}.npy")
    if os.path.exists(path):
        return np.load(path)
    vecs = model.encode(texts, normalize_embeddings=True, batch_size=64)
    os.makedirs(EMBED_CACHE_DIR, exist_ok=True)
    np.save(path, vecs)
    return vecs

model = load_model()
vectors = load_vectors()

def rank(scores):
    return sorted(range(len(chunks)), key=lambda i: -scores[i])

def search(question, k=5):
    keyword = rank(bm25.get_scores(tokenize(question)))
    meaning = rank(vectors @ model.encode(question, normalize_embeddings=True))
    if MODE == "bm25":
        best = keyword
    elif MODE == "vector":
        best = meaning
    else:
        # Reciprocal Rank Fusion: a high place in either list earns more points
        points = [0.0] * len(chunks)
        for ranking in (keyword, meaning):
            for place, i in enumerate(ranking, start=1):
                points[i] += 1 / (60 + place)
        best = rank(points)
    return [chunks[i] for i in best[:k]]

if __name__ == "__main__":
    print(len(chunks), "chunks")
    while True:
        question = input("\nQuestion (or press Enter to quit): ")
        if not question:
            break
        for c in search(question):
            print(f"\n[{c['doc']}] {c['text'][:300]}...")