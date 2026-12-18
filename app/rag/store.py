"""向量存取：manual_chunks 表 CRUD + 余弦相似度检索。"""

import json
import math

from sqlalchemy import delete, select

from app.db.database import SessionLocal
from app.db.models import ManualChunk


def save_chunks(rows: list[dict]) -> int:
    """全量存入手册分块（先清空旧数据），返回存入数。"""
    with SessionLocal() as session:
        session.execute(delete(ManualChunk))
        for row in rows:
            session.add(ManualChunk(
                source=row["source"],
                title=row["title"],
                content=row["content"],
                embedding_json=json.dumps(row["embedding"]),
            ))
        session.commit()
    return len(rows)


def search(query_vec: list[float], top_k: int = 3) -> list[dict]:
    """余弦相似度检索 top-k 分块。"""
    with SessionLocal() as session:
        chunks = session.scalars(select(ManualChunk)).all()
    scored = []
    for c in chunks:
        vec = json.loads(c.embedding_json)
        scored.append((cosine(query_vec, vec), c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"source": c.source, "title": c.title, "content": c.content, "score": s}
        for s, c in scored[:top_k]
    ]


def cosine(a: list[float], b: list[float]) -> float:
    """余弦相似度。"""
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0
