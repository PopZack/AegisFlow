"""RAG 管道：手册导入 + 任务检索接口。"""

import logging

from app.rag.chunker import load_manuals
from app.rag.embedder import embed
from app.rag.store import save_chunks, search

logger = logging.getLogger(__name__)


def import_manuals() -> int:
    """导入全部手册：读取→分块→向量化→存库，返回分块数。"""
    manuals = load_manuals()
    rows = []
    for manual in manuals:
        vectors = embed(manual["chunks"])
        for chunk, vector in zip(manual["chunks"], vectors):
            rows.append({
                "source": manual["source"],
                "title": manual["title"],
                "content": chunk,
                "embedding": vector,
            })
    count = save_chunks(rows)
    logger.info("手册导入完成：%d 本，%d 个分块", len(manuals), count)
    return count


def retrieve(query: str, top_k: int = 3) -> list[dict]:
    """任务文本检索相关手册分块。"""
    query_vec = embed([query])[0]
    return search(query_vec, top_k)
