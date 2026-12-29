"""Memory 存取：两级准入写入 + confirmed 召回（TTL 过期排除，命中计数）。"""

import json
from datetime import timedelta

from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import DEFAULT_OWNER, Memory, utc_now
from app.rag.store import cosine

MEMORY_TTL_DAYS = 30
CONFIRM_THRESHOLD = 0.7


def save_memory(task_id: str, content: str, confidence: float, embedding: list[float],
                status: str = "candidate", source_run_id: str = "", kind: str = "fact") -> None:
    """存入一条经验（status: candidate/confirmed），TTL 从现在起算。"""
    with SessionLocal() as session:
        session.add(Memory(
            task_id=task_id,
            content=content,
            confidence=confidence,
            embedding_json=json.dumps(embedding),
            expires_at=utc_now() + timedelta(days=MEMORY_TTL_DAYS),
            status=status,
            source_run_id=source_run_id,
            kind=kind,
        ))
        session.commit()


def recall(query_vec: list[float], top_k: int = 3) -> list[dict]:
    """召回已确认且未过期的相似经验 top-k（相似度 > 0.3），命中后 used_count += 1。"""
    with SessionLocal() as session:
        memories = session.scalars(
            select(Memory).where(Memory.status == "confirmed", Memory.expires_at > utc_now(), Memory.owner_id == DEFAULT_OWNER)
        ).all()
        scored = [(cosine(query_vec, json.loads(m.embedding_json)), m) for m in memories]
        scored.sort(key=lambda x: x[0], reverse=True)
        hits = [(s, m) for s, m in scored[:top_k] if s > 0.3]
        for _, m in hits:
            m.used_count += 1
            m.updated_at = utc_now()
        session.commit()
        return [
            {"content": m.content, "confidence": m.confidence, "score": s}
            for s, m in hits
        ]
