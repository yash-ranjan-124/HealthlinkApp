"""Guard the application boundary and check mappings against migrated PostgreSQL."""
import ast
from pathlib import Path

from sqlalchemy import inspect

from healthlink.platform.db import engine
from healthlink.platform.models import Base


def test_runtime_uses_statement_builders():
    apps = Path(__file__).resolve().parents[1] / "apps"
    violations = []
    for folder in (apps / "api" / "healthlink", apps / "worker"):
        for path in folder.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call):
                    name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                    if name in {"text", "exec_driver_sql"}:
                        violations.append(f"{path.name}:{node.lineno}")
    assert not violations, violations


def test_mappings_match_migrated_columns_and_keys():
    inspector = inspect(engine())
    tables = Base.metadata.sorted_tables
    assert {t.name for t in tables} == set(inspector.get_table_names(schema="healthlink"))
    for table in tables:
        columns = inspector.get_columns(table.name, schema=table.schema)
        assert {c["name"] for c in columns} == set(table.columns.keys()), table.name
        key = inspector.get_pk_constraint(table.name, schema=table.schema)
        assert key["constrained_columns"] == list(table.primary_key.columns.keys()), table.name
