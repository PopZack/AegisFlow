"""RAG 评测：标注集 Recall@3（V9 7.11 第 5 步），需加载 embedding 模型。"""

import json
from pathlib import Path

import pytest

from app.db.database import engine
from app.db.models import Base
from app.db.schema_update import ensure_columns
from app.rag.pipeline import import_manuals, retrieve

LABELS = json.loads((Path(__file__).parent / "eval" / "rag_labels.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session", autouse=True)
def _init_index():
    """评测自带索引：在当前测试库建表补列并增量导入手册（不依赖其他模块设置的 DATABASE_URL）。"""
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    import_manuals()


@pytest.mark.eval
@pytest.mark.parametrize("item", LABELS, ids=lambda i: i["query"])
def test_rag_recall_at_3(item):
    """top-3 命中必须包含标注来源的手册；未命中时打印实际命中便于调参。"""
    hits = retrieve(item["query"])
    assert item["source"] in {h["source"] for h in hits}, [(h["source"], round(h["score"], 3)) for h in hits]
