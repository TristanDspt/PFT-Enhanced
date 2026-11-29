# tests/test_constants.py

import re
from pathlib import Path

import pytest

from core.constants import MovementType

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_movement_type_matches_sql_check():
    """Les valeurs de MovementType sont exactement celles du CHECK ck_movement_type du schéma v2."""
    sql = (PROJECT_ROOT / "db" / "schema" / "create_schema_v2.sql").read_text(encoding="utf-8")
    block = re.search(r"ck_movement_type CHECK \(movement_type IN \((.*?)\)\)", sql, re.DOTALL).group(1)
    sql_values = set(re.findall(r"'(\w+)'", block))

    enum_values = {m.value for m in MovementType}

    only_in_enum = enum_values - sql_values
    only_in_sql = sql_values - enum_values

    if only_in_enum or only_in_sql:
        pytest.fail(
            f"MovementType et le CHECK SQL ont divergé.\n"
            f"  Dans l'enum seulement : {sorted(only_in_enum)}\n"
            f"  Dans le SQL seulement : {sorted(only_in_sql)}"
        )