from datetime import datetime

import pandas as pd
import pytest

from salesflow.schema import REQUIRED


@pytest.fixture
def raw():
    data = pd.DataFrame([
        ["A1", datetime(2026, 1, 2), "Kalem", "Ofis", 2, 10],
        ["A2", datetime(2026, 2, 3), "Defter", "Ofis", 3, 20],
        ["A3", datetime(2026, 2, 4), "Mouse", "Elektronik", 1, 100],
    ], columns=REQUIRED)
    data["kaynak"] = "test.xlsx"
    data["sayfa"] = "Satışlar"
    data["satir"] = [2, 3, 4]
    return data
