"""关键词通道：CJK 二元组 + 英文单词重叠得分（FTS5 分词对中文不友好，改用纯 Python）。"""

import re

_WORD = re.compile(r"[A-Za-z0-9_]+")
_CJK = re.compile(r"[\u4e00-\u9fff]+")


def terms(text: str) -> set[str]:
    """提取检索词：英文/数字单词小写 + 连续中文的二元组（单字保留）。"""
    out = {w.lower() for w in _WORD.findall(text)}
    for run in _CJK.findall(text):
        grams = [run[i:i + 2] for i in range(len(run) - 1)] or [run]
        out.update(grams)
    return out


def score(query: str, content: str) -> float:
    """关键词得分 = 命中词数 / 查询词数（无查询词记 0）。"""
    q = terms(query)
    return len(q & terms(content)) / len(q) if q else 0.0
