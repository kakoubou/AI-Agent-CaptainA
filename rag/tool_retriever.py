import os
import logging
import warnings
import numpy as np
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", message=".*unauthenticated.*")
warnings.filterwarnings("ignore", message=".*symlinks.*")

PROJECT_ROOT = Path(__file__).parent.parent
TOOLS_DIR = PROJECT_ROOT / "memory" / "reference" / "skills"
MODEL_CACHE = PROJECT_ROOT / "models" / "embeddings"
MODEL_NAME = "BAAI/bge-small-zh"

_model = None
_embeddings: np.ndarray | None = None
_tool_docs: list[tuple[str, str]] = []  # (name, content)
_index_mtimes: dict[str, float] = {}


def _get_model():
    global _model
    if _model is None:
        from transformers import logging as hf_logging
        hf_logging.set_verbosity_error()
        hf_logging.disable_progress_bar()
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_NAME, cache_folder=str(MODEL_CACHE))
    return _model


def _needs_rebuild() -> bool:
    if _embeddings is None:
        return True
    files = list(TOOLS_DIR.glob("*.txt"))
    current = {f.name: f.stat().st_mtime for f in files}
    return current != _index_mtimes


def _build_index() -> None:
    global _embeddings, _tool_docs, _index_mtimes

    files = sorted(TOOLS_DIR.glob("*.txt"))
    docs = []
    for f in files:
        content = f.read_text(encoding="utf-8", errors="ignore").strip()
        if content:
            docs.append((f.stem, content))

    if not docs:
        _embeddings = None
        _tool_docs = []
        _index_mtimes = {}
        return

    model = _get_model()
    vecs = model.encode([d[1] for d in docs], normalize_embeddings=True)
    _embeddings = np.array(vecs, dtype=np.float32)
    _tool_docs = docs
    _index_mtimes = {f.name: f.stat().st_mtime for f in files}


def retrieve_tools(query: str, top_k: int = 3) -> str:
    if not TOOLS_DIR.exists() or not any(TOOLS_DIR.glob("*.txt")):
        return ""

    if _needs_rebuild():
        _build_index()

    if _embeddings is None:
        return ""

    model = _get_model()
    q_vec = model.encode([query], normalize_embeddings=True)
    q_vec = np.array(q_vec, dtype=np.float32)

    scores = (_embeddings @ q_vec.T).flatten()
    ranked = np.argsort(scores)[::-1]

    results = []
    for i in ranked[:top_k]:
        if scores[i] > 0.2:
            results.append(_tool_docs[i][1])

    return "\n\n".join(results)
