"""混合检索融合与重排：RRF 合并向量/关键词两路，再按权重重排（V9 7.11）。"""

from app.core.config import settings
from app.rag.keyword import score as keyword_score

RRF_K = 60
TOP_PER_CHANNEL = 20


def fuse(vector_hits: list[dict], keyword_hits: list[dict]) -> list[dict]:
    """RRF 融合两路排名：每路按名次贡献 1/(k+rank)，同分块累加，返回按 rrf 降序的候选。"""
    merged: dict[tuple[str, int], dict] = {}
    for hits in (vector_hits, keyword_hits):
        for rank, hit in enumerate(hits, 1):
            key = (hit["source"], hit["chunk_index"])
            item = merged.setdefault(key, {**hit, "rrf": 0.0})
            item["rrf"] += 1 / (RRF_K + rank)
    return sorted(merged.values(), key=lambda c: c["rrf"], reverse=True)


def rerank(query: str, candidates: list[dict], top_k: int = 3) -> list[dict]:
    """重排：向量相似度×0.6 + 关键词命中×0.3 + 标题匹配×0.1（权重可配）；低于阈值剔除。"""
    for c in candidates:
        c["keyword"] = keyword_score(query, c["content"])
        c["title_hit"] = keyword_score(query, c["title"])
        c["score"] = (settings.rag_weight_vector * c["score"] + settings.rag_weight_keyword * c["keyword"]
                      + settings.rag_weight_title * c["title_hit"])
    ranked = [c for c in candidates if c["score"] >= settings.rag_min_score]
    return sorted(ranked, key=lambda c: c["score"], reverse=True)[:top_k]
