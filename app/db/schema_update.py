"""幂等加列：create_all 只建缺失的表，不会给旧表补列。"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (表名, 列名, 列定义)；随各补全项逐条追加，每条单独报审
COLUMNS: list[tuple[str, str, str]] = [
    ("approvals", "args_hash", "VARCHAR(64) DEFAULT ''"),
    ("approvals", "expires_at", "DATETIME"),
    ("tasks", "cancel_requested", "BOOLEAN DEFAULT 0"),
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