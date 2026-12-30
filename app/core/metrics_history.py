"""系统指标历史：后台每 5 秒采样 CPU/内存到内存环形缓冲（保留 30 分钟），供工作台趋势图使用；重启后重新累积。"""
import asyncio
import logging
import time
from collections import deque

from app.tools.readonly import get_system_metrics

INTERVAL = 5
KEEP = 30 * 60 // INTERVAL
_points: deque[dict] = deque(maxlen=KEEP)


def record() -> None:
    """采样一次并追加到缓冲（含阻塞 1 秒的 CPU 采样，需在线程池中调用）。"""
    m = get_system_metrics()
    _points.append({"ts": time.time(), "cpu": m["cpu_percent"], "mem": m["memory_percent"]})


def history(minutes: int = 30) -> list[dict]:
    """返回最近 minutes 分钟的采样点（按时间升序）。"""
    since = time.time() - minutes * 60
    return [p for p in _points if p["ts"] >= since]


async def sample_forever() -> None:
    """后台循环采样直到被取消；采样放到线程池，避免阻塞事件循环。"""
    while True:
        try:
            await asyncio.to_thread(record)
        except Exception as e:  # noqa: BLE001  采样失败不影响服务，记录后下一轮重试
            logging.getLogger(__name__).warning("metrics sample failed: %s", e)
        await asyncio.sleep(INTERVAL)
