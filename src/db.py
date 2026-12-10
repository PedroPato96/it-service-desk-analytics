"""SQLite version of the dataset, so every metric can also be answered in SQL.

    python -m src.db                      # builds data/service_desk.db
    python -m src.db 02_sla_by_category   # runs sql/02_sla_by_category.sql and prints it

The queries live in sql/*.sql. SQLite ships with Python, so nothing extra to install.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SQL_DIR = ROOT / "sql"
DB_PATH = DATA_DIR / "service_desk.db"

DATETIME_COLS = {"tickets": ["opened_at", "first_response_at", "resolved_at"]}
DATE_COLS = {"inventory": ["purchase_date", "warranty_end", "retired_date"]}


def _prepare(name: str, df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in DATETIME_COLS.get(name, []):
        df[c] = pd.to_datetime(df[c]).dt.strftime("%Y-%m-%d %H:%M:%S")
    for c in DATE_COLS.get(name, []):
        df[c] = pd.to_datetime(df[c]).dt.strftime("%Y-%m-%d")
    for c in df.columns:
        if df[c].dtype == bool:
            df[c] = df[c].astype(int)
    return df


def connect(data_dir: Path = DATA_DIR, db_path: Path | str = ":memory:") -> sqlite3.Connection:
    """Load tickets, inventory and employees into SQLite and return the connection."""
    con = sqlite3.connect(db_path)
    for name in ("tickets", "inventory", "employees"):
        df = pd.read_csv(data_dir / f"{name}.csv")
        _prepare(name, df).to_sql(name, con, index=False, if_exists="replace")
    con.executescript("""
        CREATE INDEX IF NOT EXISTS ix_tickets_asset ON tickets(asset_id);
        CREATE INDEX IF NOT EXISTS ix_tickets_opened ON tickets(opened_at);
        CREATE INDEX IF NOT EXISTS ix_inventory_asset ON inventory(asset_id);
    """)
    return con


def query_names() -> list[str]:
    return sorted(p.stem for p in SQL_DIR.glob("*.sql"))


def run(con: sqlite3.Connection, name: str) -> pd.DataFrame:
    sql = (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")
    return pd.read_sql_query(sql, con)


def main() -> None:
    if len(sys.argv) > 1:
        con = connect()
        with pd.option_context("display.width", 160, "display.max_columns", 20):
            print(run(con, sys.argv[1]).head(30).to_string(index=False))
        return
    if DB_PATH.exists():
        DB_PATH.unlink()
    connect(db_path=DB_PATH).close()
    print(f"SQLite database written to {DB_PATH}")
    print("Queries:", ", ".join(query_names()))


if __name__ == "__main__":
    main()
