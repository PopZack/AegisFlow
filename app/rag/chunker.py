"""手册分块：读取 docs/manual/*.md，清洗并按段落分块。"""

from hashlib import sha1
from pathlib import Path

MANUAL_DIR = Path("docs/manual")
CHUNK_SIZE = 500


def load_manuals() -> list[dict]:
    """读取全部手册，返回 [{source, title, hash, chunks}]（hash 为全文 SHA1，用于增量索引）。"""
    manuals = []
    for path in sorted(MANUAL_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = _extract_title(text, path.stem)
        chunks = _chunk(text)
        manuals.append({"source": path.name, "title": title, "hash": sha1(text.encode("utf-8")).hexdigest(), "chunks": chunks})
    return manuals


def _extract_title(text: str, fallback: str) -> str:
    """取第一个 # 标题作为手册标题，没有则用文件名。"""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _chunk(text: str) -> list[str]:
    """按空行分段，短段合并、长段按 CHUNK_SIZE 切分。"""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks = []
    buffer = ""
    for para in paragraphs:
        if len(buffer) + len(para) + 2 <= CHUNK_SIZE:
            buffer = f"{buffer}\n\n{para}" if buffer else para
        else:
            if buffer:
                chunks.append(buffer)
            while len(para) > CHUNK_SIZE:
                chunks.append(para[:CHUNK_SIZE])
                para = para[CHUNK_SIZE:]
            buffer = para
    if buffer:
        chunks.append(buffer)
    return chunks
