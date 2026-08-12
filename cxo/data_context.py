"""
Grounding layer: converts a raw P&L / KPI upload (CSV or JSON) into a compact,
LLM-friendly text summary that gets injected into every persona's prompt.

This is what keeps the board's advice tied to actual numbers instead of
generic-sounding but ungrounded commentary. See DESIGN_WRITEUP.md, "Grounding
& reliability" for the reasoning and known limitations.
"""

from __future__ import annotations
import json
import io
import pandas as pd

MAX_SUMMARY_CHARS = 3500  # keep grounding block small enough to not drown persona prompts


def load_dataframe(file_bytes: bytes, filename: str) -> pd.DataFrame:
    if filename.lower().endswith(".json"):
        data = json.loads(file_bytes.decode("utf-8"))
        # accept either a list-of-records or {"records": [...]}
        records = data["records"] if isinstance(data, dict) and "records" in data else data
        return pd.DataFrame(records)
    # default: CSV
    return pd.read_csv(io.BytesIO(file_bytes))


def summarize(df: pd.DataFrame, max_chars: int = MAX_SUMMARY_CHARS) -> str:
    """Build a compact textual summary of the uploaded data.

    Strategy: show column names + dtypes, then the full table if small, else
    the last N rows (most recent periods) plus simple aggregate stats for any
    numeric columns. This is intentionally simple/deterministic (no LLM call)
    so the summary is reproducible and auditable.
    """
    lines = []
    lines.append(f"Data columns: {', '.join(df.columns)}")
    lines.append(f"Rows: {len(df)}")

    numeric_cols = df.select_dtypes("number").columns.tolist()
    if numeric_cols:
        lines.append("\nAggregate stats (numeric columns):")
        stats = df[numeric_cols].describe().loc[["mean", "min", "max"]].round(2)
        lines.append(stats.to_string())

    lines.append("\nFull data (most recent periods last, if a period/date column exists):")
    sort_col = next((c for c in df.columns if c.lower() in ("period", "date", "quarter", "month")), None)
    display_df = df.sort_values(sort_col) if sort_col else df
    table_str = display_df.to_string(index=False)

    summary = "\n".join(lines) + "\n" + table_str
    if len(summary) > max_chars:
        # fall back to just the last 12 rows if the full table is too large
        display_df = display_df.tail(12)
        table_str = display_df.to_string(index=False)
        summary = "\n".join(lines) + "\n[...older rows truncated...]\n" + table_str
    return summary[:max_chars]


def build_context_block(df: pd.DataFrame | None) -> str:
    if df is None or df.empty:
        return (
            "No company P&L/KPI data has been uploaded for this session. "
            "Answer using general business judgment, but explicitly flag that your "
            "advice is not grounded in real company figures and ask the CEO to upload data."
        )
    return "COMPANY DATA PROVIDED FOR THIS SESSION (P&L / KPIs):\n" + summarize(df)
