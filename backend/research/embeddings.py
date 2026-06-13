"""Local embeddings (sentence-transformers) backed by a Chroma vector store.

Embeddings are computed on-device and persisted to disk under settings.chroma_dir,
one collection per project, so they can be reused for future reference (RAG).
"""
import hashlib
from functools import lru_cache

from backend.config import settings


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.embedding_model)


@lru_cache(maxsize=1)
def _chroma():
    import chromadb

    return chromadb.PersistentClient(path=settings.chroma_dir)


def _collection(project_id: int):
    return _chroma().get_or_create_collection(name=f"project_{project_id}")


def embed_texts(texts: list[str]) -> list[list[float]]:
    return _model().encode(texts, normalize_embeddings=True).tolist()


def chunk_text(text: str) -> list[str]:
    """Split text into overlapping character windows."""
    text = text.strip()
    if not text:
        return []
    size, overlap = settings.chunk_size, settings.chunk_overlap
    step = max(1, size - overlap)
    return [text[i : i + size] for i in range(0, len(text), step) if text[i : i + size].strip()]


def add_documents(project_id: int, docs: list[dict]) -> int:
    """Chunk, embed, and upsert documents. Returns the number of chunks stored.

    Each doc is {title, url, content}. Chunk ids are deterministic (url hash + index)
    so re-running research upserts rather than duplicating.
    """
    ids, texts, metadatas = [], [], []
    for doc in docs:
        url = doc.get("url", "")
        url_hash = hashlib.md5(url.encode()).hexdigest()[:10]
        for i, chunk in enumerate(chunk_text(doc.get("content", ""))):
            ids.append(f"{url_hash}-{i}")
            texts.append(chunk)
            metadatas.append({"url": url, "title": doc.get("title", "")})

    if not texts:
        return 0

    embeddings = embed_texts(texts)
    _collection(project_id).upsert(
        ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas
    )
    return len(texts)


def search(project_id: int, query: str, k: int = 5) -> list[dict]:
    """Return the top-k stored chunks most similar to `query`."""
    collection = _collection(project_id)
    if collection.count() == 0:
        return []
    query_embedding = embed_texts([query])[0]
    res = collection.query(query_embeddings=[query_embedding], n_results=k)

    hits = []
    documents = (res.get("documents") or [[]])[0]
    metadatas = (res.get("metadatas") or [[]])[0]
    distances = (res.get("distances") or [[]])[0]
    for doc, meta, dist in zip(documents, metadatas, distances):
        meta = meta or {}
        hits.append(
            {
                "text": doc,
                "url": meta.get("url", ""),
                "title": meta.get("title", ""),
                # Cosine distance -> similarity score in [0, 1].
                "score": round(1.0 - float(dist), 4),
            }
        )
    return hits
