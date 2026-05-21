import re
from pathlib import Path
from rank_bm25 import BM25Okapi

PROJECT_ROOT = Path(__file__).parent.parent
SOURCE_DIRS = [
    PROJECT_ROOT / "memory" / "history",
    PROJECT_ROOT / "memory" / "reference",
]


def _tokenize(text: str) -> list[str]:
    return re.findall(r'[一-鿿]|[a-zA-Z0-9]+', text.lower())


_TOOLS_SUBDIR = PROJECT_ROOT / "memory" / "reference" / "skills"


def _load_docs() -> list[tuple[str, str]]:
    docs = []
    for d in SOURCE_DIRS:
        if not d.exists():
            continue
        for f in sorted(d.rglob("*")):
            if not f.is_file() or f.suffix not in (".txt", ".md"):
                continue
            if _TOOLS_SUBDIR in f.parents:
                continue
            text = f.read_text(encoding="utf-8", errors="ignore").strip()
            if text:
                docs.append((text, f.name))
    return docs


def retrieve(query: str, top_k: int = 3) -> str:
    docs = _load_docs()
    if not docs:
        return ""

    contents = [d[0] for d in docs]
    labels = [d[1] for d in docs]
    tokenized = [_tokenize(c) for c in contents]

    bm25 = BM25Okapi(tokenized)
    scores = bm25.get_scores(_tokenize(query))
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    results = []
    for i in ranked[:top_k]:
        if scores[i] > 0:
            results.append(f"[{labels[i]}]\n{contents[i]}")

    return "\n\n".join(results)
