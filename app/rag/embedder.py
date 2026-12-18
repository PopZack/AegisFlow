"""Embedding：本地 sentence-transformers，离线向量化。"""

from sentence_transformers import SentenceTransformer

_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")


def embed(texts: list[str]) -> list[list[float]]:
    """批量向量化，返回与 texts 等长的向量列表。"""
    vectors = _model.encode(texts, normalize_embeddings=True)
    return [v.tolist() for v in vectors]
