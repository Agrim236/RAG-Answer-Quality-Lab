import glob
from search import search, chunks

print("files:", len(glob.glob("data/*.txt")), "chunks:", len(chunks))

for question, doc, evidence in [
    ("When was Chandrayaan-3 launched?", "Chandrayaan-3", "14 July 2023"),
    ("Who was the first Indian in space?", "Rakesh Sharma", "first Indian"),
]:
    print("\n" + question)
    matches = [c for c in chunks
               if c["doc"] == doc and evidence.lower() in c["text"].lower()]
    print("chunks containing the evidence:", len(matches))
    print("search returned:", [c["doc"] for c in search(question)])