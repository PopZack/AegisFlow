"""事件总线：publish 为事件分配 task 内递增 seq，默认落库并写热缓存；persist=False 的瞬时事件（流式增量）只写缓存。"""
import json
import threading

from sqlalchemy import func, select

from app.core.redact import redact_obj
from app.core.trace import get_run_id
from app.db.database import SessionLocal
from app.db.models import RunEvent


class EventBus:
    """事件总线：落库持久化 + 内存热缓存（最近 200 条）+ task 内 seq 计数器。"""

    def __init__(self) -> None:
        self._events: dict[str, list[tuple[int, dict]]] = {}
        self._seq: dict[str, int] = {}
        self._lock = threading.Lock()

    def publish(self, task_id: str, event: dict, persist: bool = True) -> None:
        """发布事件：seq 在 task 内递增；persist=True 时落库（默认），False 时只写热缓存（流式增量）。"""
        with self._lock:
            seq = self._seq.get(task_id)
            if seq is None:
                with SessionLocal() as session:
                    seq = session.execute(
                        select(func.max(RunEvent.seq)).where(RunEvent.task_id == task_id)
                    ).scalar() or 0
            seq += 1
            self._seq[task_id] = seq
            if persist:
                with SessionLocal() as session:
                    session.add(RunEvent(
                        run_id=get_run_id(),
                        task_id=task_id,
                        seq=seq,
                        type=event.get("type", ""),
                        payload_json=json.dumps(redact_obj(event), ensure_ascii=False),
                    ))
                    session.commit()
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
