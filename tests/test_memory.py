"""Memory 准入回归：两级分流、confirmed 召回、used_count 计数。"""
import os

os.environ["DATABASE_URL"] = "sqlite:///test_memory.db"

import pytest
from sqlalchemy import delete, select

from app.db.database import SessionLocal, engine
from app.db.models import Base, Memory
from app.memory.store import recall, save_memory


@pytest.fixture(scope="session", autouse=True)
def _init_memory_db():
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        session.execute(delete(Memory))
        session.commit()


def test_admission_and_recall():
    """candidate 不召回、confirmed 召回且 used_count 递增。"""
    vec = [1.0, 0.0]
    save_memory("t-mem", "候选经验", 0.5, vec, status="candidate", source_run_id="r1")
    save_memory("t-mem", "确认经验", 0.9, vec, status="confirmed", source_run_id="r1")
    hits = recall(vec)
    assert [h["content"] for h in hits] == ["确认经验"]
    with SessionLocal() as session:
        rows = session.scalars(select(Memory).where(Memory.task_id == "t-mem")).all()
        counts = {r.content: r.used_count for r in rows}
    assert counts["候选经验"] == 0
    assert counts["确认经验"] == 1
    recall(vec)
    with SessionLocal() as session:
        row = session.scalars(
            select(Memory).where(Memory.task_id == "t-mem", Memory.status == "confirmed")
        ).first()
        assert row.used_count == 2
