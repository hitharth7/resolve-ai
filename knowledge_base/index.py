import json
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def build():
    from sentence_transformers import SentenceTransformer

    import faiss

    chunks = []
    for path in sorted((ROOT / "notes").glob("*.md")):
        metadata, body = path.read_text().split("\n", 1)
        kind, service, category = metadata.split("|")
        for index, paragraph in enumerate(body.strip().split("\n\n")):
            chunks.append({"id": f"{path.stem}:{index + 1}", "source": path.name, "kind": kind,
                           "service": service, "category": category, "text": paragraph})
    model = SentenceTransformer(MODEL, device="cpu")
    texts = [chunk["text"] for chunk in chunks]
    vectors = model.encode(texts, normalize_embeddings=True).astype("float32")
    # Store vectors and metadata together so the runtime reader can filter before ranking.
    np.savez_compressed(ROOT / "index.npz", vectors=vectors, metadata=json.dumps(chunks))
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    faiss.write_index(index, str(ROOT / "index.faiss"))
    print(f"Indexed {len(chunks)} passages")


@lru_cache(maxsize=1)
def encoder():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Install knowledge_base/requirements.txt for semantic retrieval") from exc
    return SentenceTransformer(MODEL, device="cpu", local_files_only=True)


def retrieve(query, kind, service, category=None):
    path = ROOT / "index.npz"
    if not path.exists():
        raise ValueError("Semantic index unavailable. Run python -m knowledge_base.index in the retrieval environment")
    model = encoder()
    import faiss

    with np.load(path, allow_pickle=False) as indexed:
        chunks = json.loads(indexed["metadata"].item())
        selected = [i for i, chunk in enumerate(chunks)
                    if chunk["kind"] == kind and chunk["service"] == service
                    and (category is None or chunk["category"] == category)]
        if not selected:
            return []
        vectors = indexed["vectors"][selected]
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    vector = model.encode([query], normalize_embeddings=True).astype("float32")
    scores, ids = index.search(vector, min(3, len(selected)))
    return [{**chunks[selected[i]], "similarity": float(score)} for score, i in zip(scores[0], ids[0])]


if __name__ == "__main__":
    build()
