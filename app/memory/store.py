"""Memory 存取：memories 表写入 + 相似度召回（TTL 过期排除）。"""

import json
from datetime import timedelta

from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import Memory, utc_now
from app.rag.store import cosine

MEMORY_TTL_DAYS = 30


def save_memory(task_id: str, content: str, confidence: float, embedding: list[float]) -> None:
    """存入一条经验，TTL 从现在起算。"""
    with SessionLocal() as session:
        session.add(Memory(
            task_id=task_id,
            content=content,
            confidence=confidence,
            embedding_json=json.dumps(embedding),
            expires_at=utc_now() + timedelta(days=MEMORY_TTL_DAYS),
        ))
        session.commit()


def recall(query_vec: list[float], top_k: int = 3) -> list[dict]:
    """召回未过期的相似经验 top-k（相似度 > 0.3）。"""
    with SessionLocal() as session:
        memories = session.scalars(
            select(Memory).where(Memory.expires_at > utc_now())
        ).all()
    scored = [(cosine(query_vec, json.loads(m.embedding_json)), m) for m in memories]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"content": m.content, "confidence": m.confidence, "score": s}
        for s, m in scored[:top_k] if s > 0.3
    ]
