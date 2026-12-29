"""SSE 事件持久化回归：seq 递增、重启回源、续传。"""
import os
import uuid

os.environ["DATABASE_URL"] = "sqlite:///test_events.db"

import pytest

from app.core.events import bus
from app.db.database import engine
from app.db.models import Base


@pytest.fixture(scope="session", autouse=True)
def _init_events_db():
    Base.metadata.create_all(engine)


def test_seq_increment_and_restart_recovery():
    """publish 落库 seq 严格递增；清空内存（模拟重启）后库回源完整；after 续传精确。"""
    task_id = f"ev-{uuid.uuid4().hex[:8]}"
    for i in range(3):
        bus.publish(task_id, {"type": "demo", "n": i})
    events = bus.get_events(task_id, 0)
    assert [seq for seq, _ in events] == [1, 2, 3]
    bus._events.clear()
    recovered = bus.get_events(task_id, 0)
    assert [seq for seq, _ in recovered] == [1, 2, 3]
    assert [e["n"] for _, e in recovered] == [0, 1, 2]
    assert bus.get_events(task_id, 2) == [(3, {"type": "demo", "n": 2})]
