import threading


class EventBus:
    """进程内事件总线：按 task_id 追加事件，SSE 增量轮询读取。"""

    def __init__(self) -> None:
        self._events: dict[str, list[dict]] = {}
        self._lock = threading.Lock()

    def publish(self, task_id: str, event: dict) -> None:
        """发布事件（后台线程调用）。"""
        with self._lock:
            self._events.setdefault(task_id, []).append(event)

    def get_events(self, task_id: str, after: int = 0) -> list[dict]:
        """读取 after 之后的事件（SSE 增量拉取，断线用 after 续传）。"""
        with self._lock:
            return list(self._events.get(task_id, [])[after:])


bus = EventBus()
