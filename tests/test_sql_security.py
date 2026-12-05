import sqlite3

import pytest

from app.database.db import QueryError, execute_readonly, read_connection


@pytest.mark.parametrize("sql", [
    "DELETE FROM Customers", "UPDATE Products SET price=0", "DROP TABLE Orders",
    "INSERT INTO Customers VALUES (99,'X','x@example.test','X')",
    "ALTER TABLE Customers ADD COLUMN x TEXT", "CREATE TABLE x (id INTEGER)",
    "SELECT 1; SELECT 2", "SELECT 1; DROP TABLE Customers", "PRAGMA query_only=OFF",
    "ATTACH DATABASE ':memory:' AS other", "VACUUM", "BEGIN", "",
    "WITH x AS (SELECT 1) DELETE FROM Customers",
    "SELECT * FROM sqlite_master", "SELECT * FROM pragma_table_info('Customers')",
    "SELECT load_extension('evil')", "SELECT readfile('.env')",
    "SELECT randomblob(1000000000)", "SELECT zeroblob(1000000000)",
])
def test_reject_unsafe_queries(db_path, sql):
    with pytest.raises(QueryError):
        execute_readonly(db_path, sql)
    assert execute_readonly(db_path, "SELECT COUNT(*) FROM Customers")["rows"] == [[8]]


def test_connection_is_read_only(db_path):
    with read_connection(db_path) as connection:
        assert connection.execute("PRAGMA query_only").fetchone() == (1,)
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM Customers")


def test_query_timeout(db_path):
    with pytest.raises(QueryError, match="time limit"):
        execute_readonly(db_path, "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<100000000) SELECT SUM(x) FROM n", timeout_seconds=0.001)


def test_literal_is_not_mistaken_for_multiple_statements(db_path):
    assert execute_readonly(db_path, "SELECT 'DROP; DELETE' AS label")["rows"] == [["DROP; DELETE"]]
