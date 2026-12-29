"""RAG 管道：手册导入 + 任务检索接口。"""

import logging

from app.rag.chunker import load_manuals
from app.rag.embedder import embed
from app.rag.fusion import TOP_PER_CHANNEL, fuse, rerank
from app.rag.keyword import score as keyword_score
from app.rag.store import changed_manuals, save_retrievals, scored_chunks, upsert_chunks

logger = logging.getLogger(__name__)


def import_manuals() -> int:
    """增量导入：仅对新增或 hash 变化的手册重新向量化，返回本次写入的分块数。"""
    manuals = load_manuals()
    changed = changed_manuals(manuals)
    count = 0
    for manual in changed:
        vectors = embed(manual["chunks"])
        rows = [{"title": manual["title"], "content": chunk, "embedding": vector} for chunk, vector in zip(manual["chunks"], vectors)]
        count += upsert_chunks(manual["source"], manual["hash"], rows)
    logger.info("手册增量导入完成：%d 本待更新，%d 个分块", len(changed), count)
    return count


def retrieve(query: str, top_k: int = 3, run_id: str | None = None) -> list[dict]:
    """混合检索：向量全量打分 + 关键词通道 → RRF 融合 → 权重重排 → top-k；未达阈值返回空。
    传入 run_id 时把融合后的 top-20 候选落库为检索明细（可观测性）。"""
    candidates = scored_chunks(embed([query])[0])
    keyword_ranked = sorted(candidates, key=lambda c: keyword_score(query, c["content"]), reverse=True)
    fused = fuse(candidates[:TOP_PER_CHANNEL], keyword_ranked[:TOP_PER_CHANNEL])
    if run_id:
        save_retrievals(run_id, query, fused)
    return rerank(query, fused, top_k)
