import sqlite3

import pytest

from app.database.db import execute_readonly
from app.database.seed import initialize_database


def test_initialization_is_idempotent(db_path):
    initialize_database(db_path)
    with sqlite3.connect(db_path) as connection:
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        assert {row[0] for row in tables} == {"Customers", "Products", "Orders", "Order_Items"}
        assert [connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                for name in ["Customers", "Products", "Orders", "Order_Items"]] == [8, 8, 10, 20]


def test_relationships_and_foreign_keys(db_path):
    with sqlite3.connect(db_path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO Orders VALUES (99,999,'2026-01-01','completed')")
        assert connection.execute("SELECT COUNT(*) FROM Order_Items i JOIN Orders o USING(order_id) JOIN Products p USING(product_id) JOIN Customers c USING(customer_id)").fetchone() == (20,)


def test_known_business_answers(db_path):
    result = execute_readonly(db_path, "SELECT SUM(i.quantity*i.unit_price) FROM Order_Items i JOIN Orders o USING(order_id) WHERE o.order_status='completed'")
    # Manually reconciled monthly totals: January 19,200 + February 13,600 + March 45,800.
    assert result["rows"] == [[78600]]
    assert execute_readonly(db_path, "SELECT product_name FROM Products WHERE product_id NOT IN (SELECT product_id FROM Order_Items)")["rows"] == [["Travel Pouch"]]


def test_documented_revenue_rankings_and_months(db_path):
    ranking = execute_readonly(db_path, "SELECT p.product_name, SUM(i.quantity*i.unit_price) AS revenue FROM Products p JOIN Order_Items i USING(product_id) JOIN Orders o USING(order_id) WHERE o.order_status='completed' GROUP BY p.product_id ORDER BY revenue DESC LIMIT 5")
    assert ranking["rows"] == [["Mechanical Keyboard", 24500], ["USB-C Hub", 13500],
                               ["Laptop Stand", 10200], ["Wireless Mouse", 9900], ["Notebook Set", 9300]]
    months = execute_readonly(db_path, "SELECT strftime('%Y-%m',o.order_date), SUM(i.quantity*i.unit_price) FROM Orders o JOIN Order_Items i USING(order_id) WHERE o.order_status='completed' GROUP BY 1 ORDER BY 1")
    assert months["rows"] == [["2026-01", 19200], ["2026-02", 13600], ["2026-03", 45800]]
