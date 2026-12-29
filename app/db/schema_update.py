"""幂等加列：create_all 只建缺失的表，不会给旧表补列。"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (表名, 列名, 列定义)；随各补全项逐条追加，每条单独报审
COLUMNS: list[tuple[str, str, str]] = [
    ("approvals", "args_hash", "VARCHAR(64) DEFAULT ''"),
    ("approvals", "expires_at", "DATETIME"),
    ("tasks", "cancel_requested", "BOOLEAN DEFAULT 0"),
    ("memories", "kind", "VARCHAR(20) DEFAULT 'fact'"),
    ("memories", "status", "VARCHAR(20) DEFAULT 'candidate'"),
    ("memories", "source_run_id", "VARCHAR(36) DEFAULT ''"),
    ("memories", "used_count", "INTEGER DEFAULT 0"),
    ("memories", "updated_at", "DATETIME"),
    ("llm_calls", "model", "VARCHAR(50) DEFAULT ''"),
    ("llm_calls", "price", "REAL DEFAULT 0.0"),
    ("manual_chunks", "doc_hash", "VARCHAR(64) DEFAULT ''"),
    ("manual_chunks", "chunk_index", "INTEGER DEFAULT 0"),
    ("agent_runs", "graph_version", "VARCHAR(20) DEFAULT ''"),
    ("agent_runs", "prompt_version", "VARCHAR(12) DEFAULT ''"),
    ("tasks", "owner_id", "VARCHAR(36) DEFAULT 'local'"),
    ("agent_runs", "owner_id", "VARCHAR(36) DEFAULT 'local'"),
    ("approvals", "owner_id", "VARCHAR(36) DEFAULT 'local'"),
    ("memories", "owner_id", "VARCHAR(36) DEFAULT 'local'"),
]


def ensure_columns(engine: Engine) -> list[str]:
    added: list[str] = []
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    for table, column, ddl in COLUMNS:
        if table not in existing_tables:
            continue
        if column in {c["name"] for c in inspector.get_columns(table)}:
            continue
        with engine.begin() as conn:
            conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {column} {ddl}'))
        added.append(f"{table}.{column}")
    return added