import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from cxo.data_context import load_dataframe, summarize, build_context_block


SAMPLE_CSV = b"""quarter,revenue,gross_margin_pct
Q1 2025,4200000,54.0
Q2 2025,4550000,54.0
Q3 2025,4600000,48.0
"""


def test_load_dataframe_csv():
    df = load_dataframe(SAMPLE_CSV, "sample.csv")
    assert list(df.columns) == ["quarter", "revenue", "gross_margin_pct"]
    assert len(df) == 3


def test_load_dataframe_json_list():
    raw = b'[{"quarter": "Q1", "revenue": 100}, {"quarter": "Q2", "revenue": 200}]'
    df = load_dataframe(raw, "sample.json")
    assert len(df) == 2
    assert df.iloc[1]["revenue"] == 200


def test_summarize_includes_numeric_stats_and_rows():
    df = load_dataframe(SAMPLE_CSV, "sample.csv")
    summary = summarize(df)
    assert "revenue" in summary
    assert "Q3 2025" in summary  # most recent row present
    assert "mean" in summary or "48" in summary  # some aggregate signal present


def test_build_context_block_handles_missing_data():
    block = build_context_block(None)
    assert "No company P&L/KPI data" in block

    block = build_context_block(pd.DataFrame())
    assert "No company P&L/KPI data" in block


def test_build_context_block_with_data_includes_summary():
    df = load_dataframe(SAMPLE_CSV, "sample.csv")
    block = build_context_block(df)
    assert "COMPANY DATA PROVIDED" in block
    assert "revenue" in block
