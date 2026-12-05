"""Multiple independent safeguards surround every model-generated SQL query."""
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

TABLES = ("Customers", "Products", "Orders", "Order_Items")
MAX_ROWS = 100


class QueryError(ValueError):
    """Safe, user-facing SQL validation or execution failure."""


@contextmanager
def read_connection(path: Path):
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    try:
        connection.execute("PRAGMA query_only = ON")
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
    finally:
        connection.close()


def inspect_schema(path: Path) -> dict:
    with read_connection(path) as connection:
        tables = []
        for name in TABLES:
            columns = connection.execute(f'PRAGMA table_info("{name}")').fetchall()
            foreign_keys = connection.execute(f'PRAGMA foreign_key_list("{name}")').fetchall()
            tables.append({
                "name": name,
                "columns": [{"name": c[1], "type": c[2], "primary_key": bool(c[5]),
                             "nullable": not (c[3] or c[5])} for c in columns],
                "foreign_keys": [{"column": f[3], "references_table": f[2],
                                  "references_column": f[4]} for f in foreign_keys],
            })
    return {"tables": tables, "currency": "PKR",
            "revenue_definition": "SUM(quantity * unit_price) for completed orders only",
            "date_range": "2026-01-01 to 2026-03-31", "fictional_data": True}


def validate_sql(sql: str) -> str:
    if not sql.strip() or len(sql) > 12000:
        raise QueryError("Provide one SELECT query of at most 12,000 characters.")
    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except ParseError:
        raise QueryError("SQL could not be parsed. Use valid SQLite SELECT syntax.") from None
    if len(statements) != 1 or statements[0] is None:
        raise QueryError("Exactly one SQL statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise QueryError("Only SELECT queries are allowed.")
    forbidden = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Transaction)
    if any(isinstance(node, forbidden) for node in tree.walk()):
        raise QueryError("Only SELECT queries are allowed, including inside CTEs.")
    return tree.sql(dialect="sqlite")


def execute_readonly(path: Path, sql: str, timeout_seconds: float = 2.0) -> dict:
    validated = validate_sql(sql)
    deadline = time.monotonic() + timeout_seconds
    allowed_tables = {name.lower() for name in TABLES}
    # Deny external/system tables and dangerous or expensive allocation functions.
    blocked_functions = {"load_extension", "writefile", "readfile", "randomblob", "zeroblob"}

    def authorize(action, arg1, arg2, database, source):
        if action == sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK if (arg1 or "").lower() in allowed_tables else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_DENY if (arg2 or "").lower() in blocked_functions else sqlite3.SQLITE_OK
        if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    try:
        with read_connection(path) as connection:
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100000)
            connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 12000)
            connection.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 100)
            connection.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
            connection.set_authorizer(authorize)
            cursor = connection.execute(validated)
            columns = [description[0] for description in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS + 1)
    except sqlite3.Error as error:
        if "interrupt" in str(error).lower():
            raise QueryError("Query exceeded the execution time limit. Simplify the query.") from None
        if "no such" in str(error).lower() or "ambiguous" in str(error).lower():
            raise QueryError("Unknown or ambiguous table/column. Inspect the schema and correct the query.") from None
        raise QueryError("SQLite rejected the query. Check syntax and read-only restrictions.") from None
    return {"sql": sql, "columns": columns, "rows": [list(row) for row in rows[:MAX_ROWS]],
            "row_count": min(len(rows), MAX_ROWS), "truncated": len(rows) > MAX_ROWS}
