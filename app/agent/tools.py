import sqlite3

from langchain_core.tools import tool

from app.config import Settings
from app.database.db import QueryError, execute_readonly, inspect_schema


def build_tools(settings: Settings):
    @tool
    def inspect_database() -> dict:
        """Inspect the store's tables, columns, foreign keys, and revenue definition."""
        try:
            return inspect_schema(settings.database_path)
        except sqlite3.Error:
            return {"error": "Database is unavailable. Initialize store.db before querying."}

    @tool
    def execute_sql(sql: str) -> dict:
        """Execute one read-only SQLite SELECT. Returns columns, rows, and truncation status (100 rows maximum)."""
        try:
            return execute_readonly(settings.database_path, sql, settings.query_timeout_seconds)
        except QueryError as error:
            return {"error": str(error)}

    return [inspect_database, execute_sql]
