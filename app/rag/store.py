"""向量存取：manual_chunks 表 CRUD + 余弦相似度检索。"""

import json
import math

from sqlalchemy import delete, select

from app.db.database import SessionLocal
from app.db.models import ManualChunk, RagRetrieval


def upsert_chunks(source: str, doc_hash: str, rows: list[dict]) -> int:
    """增量写入：按 source 清旧分块后写入新分块（仅对新增或 hash 变化的文档调用），返回写入数。"""
    with SessionLocal() as session:
        session.execute(delete(ManualChunk).where(ManualChunk.source == source))
        for index, row in enumerate(rows):
            session.add(ManualChunk(
                source=source,
                title=row["title"],
                content=row["content"],
                embedding_json=json.dumps(row["embedding"]),
                doc_hash=doc_hash,
                chunk_index=index,
            ))
        session.commit()
    return len(rows)


def save_retrievals(run_id: str, query: str, hits: list[dict]) -> int:
    """落库本次检索的候选明细（调用方传融合后 top-20），rank 从 1 起，返回写入数。"""
    with SessionLocal() as session:
        session.add_all([RagRetrieval(run_id=run_id, query=query, source=h["source"], chunk_index=h["chunk_index"],
                                      score=h["score"], rank=rank) for rank, h in enumerate(hits, 1)])
        session.commit()
    return len(hits)


def changed_manuals(manuals: list[dict]) -> list[dict]:
    """返回新增或 hash 变化的手册；库中已不存在的手册顺带清理。"""
    with SessionLocal() as session:
        hashes = dict(session.execute(select(ManualChunk.source, ManualChunk.doc_hash).distinct()).all())
        for source in set(hashes) - {m["source"] for m in manuals}:
            session.execute(delete(ManualChunk).where(ManualChunk.source == source))
        session.commit()
    return [m for m in manuals if hashes.get(m["source"]) != m["hash"]]


def scored_chunks(query_vec: list[float]) -> list[dict]:
    """全量余弦打分（库规模小，暴力计算即可），返回含来源/序号/标题/内容/相似度、按相似度降序的候选。"""
    with SessionLocal() as session:
        chunks = session.scalars(select(ManualChunk)).all()
        return sorted(
            [{"source": c.source, "title": c.title, "content": c.content, "chunk_index": c.chunk_index,
              "score": cosine(query_vec, json.loads(c.embedding_json))} for c in chunks],
            key=lambda c: c["score"], reverse=True,
        )


def cosine(a: list[float], b: list[float]) -> float:
    """余弦相似度。"""
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0
