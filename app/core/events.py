"""事件总线：publish 先落库（seq 递增）再写热缓存，SSE 增量读取。"""
import json
import threading

from sqlalchemy import func, select

from app.core.redact import redact_obj
from app.core.trace import get_run_id
from app.db.database import SessionLocal
from app.db.models import RunEvent


class EventBus:
    """事件总线：落库持久化 + 内存热缓存（最近 200 条）。"""

    def __init__(self) -> None:
        self._events: dict[str, list[tuple[int, dict]]] = {}
        self._lock = threading.Lock()

    def publish(self, task_id: str, event: dict) -> None:
        """发布事件：先落库（task 内 seq 递增），再写热缓存。"""
        with SessionLocal() as session:
            max_seq = session.execute(
                select(func.max(RunEvent.seq)).where(RunEvent.task_id == task_id)
            ).scalar() or 0
            seq = max_seq + 1
            session.add(RunEvent(
                run_id=get_run_id(),
                task_id=task_id,
                seq=seq,
                type=event.get("type", ""),
                payload_json=json.dumps(redact_obj(event), ensure_ascii=False),
            ))
            session.commit()
        with self._lock:
            cache = self._events.setdefault(task_id, [])
            cache.append((seq, event))
            if len(cache) > 200:
                del cache[:-200]

    def get_events(self, task_id: str, after: int = 0) -> list[tuple[int, dict]]:
        """读取 seq > after 的 (seq, event) 元组：热缓存优先，不足回源库。"""
        with self._lock:
            cache = self._events.get(task_id, [])
            if cache and cache[0][0] <= after + 1:
                return [(seq, event) for seq, event in cache if seq > after]
        with SessionLocal() as session:
            rows = session.scalars(
                select(RunEvent).where(RunEvent.task_id == task_id, RunEvent.seq > after).order_by(RunEvent.seq)
            ).all()
            return [(r.seq, json.loads(r.payload_json)) for r in rows]


bus = EventBus()
