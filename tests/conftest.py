"""评测汇总：会话结束时打印各场景指标表。"""

from tests.eval.metrics import summary


def pytest_sessionfinish(session, exitstatus):
    """会话结束打印汇总表（无记录时不输出）。"""
    text = summary()
    if text:
        print("\n" + text)
