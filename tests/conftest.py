# tests/conftest.py

import pandas as pd
import pytest

from core.constants import MovementType


@pytest.fixture
def flows_df():
    """Flux fictifs : un apport de 1000 € sur le produit 1 (PEA, ptf 1)."""
    return pd.DataFrame({
        "portfolio_id":  [1],
        "holding_id":    [1],
        "movement_type": [MovementType.APPORT],
        "movement_date": [pd.Timestamp("2025-01-01")],
        "amount":        [-1000.0],
    })