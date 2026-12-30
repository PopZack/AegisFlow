"""脱敏：日志与落库前把疑似密钥的值替换为 ***（V9 7.13 第 4 步）。"""

import logging
import re

_KEY = re.compile(r"^(api[_-]?key|token|access_token|refresh_token|password|authorization|secret)$", re.IGNORECASE)
_PAIR = re.compile(r"""(["']?\b(?:api[_-]?key|token|password|authorization|secret)\b["']?\s*[:=]\s*)(["']?)((?:Bearer\s+)?[^"'\s,;&]+)""", re.IGNORECASE)


def redact(text: str) -> str:
    """把 key: value / key=value 形式的敏感值替换为 ***（保留键名与引号）；纯数字值视为计数不脱敏。"""
    return _PAIR.sub(lambda m: m.group(0) if m.group(3).isdigit() else f"{m.group(1)}{m.group(2)}***", text)


def redact_obj(data: dict) -> dict:
    """按键名脱敏字典：键名精确命中敏感键则值整体替换为 ***，字符串值再做文本脱敏。"""
    return {k: ("***" if _KEY.match(k.strip()) else redact(v) if isinstance(v, str) else v) for k, v in data.items()}


class RedactFilter(logging.Filter):
    """logging.Filter：对格式化后的日志消息脱敏。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True
