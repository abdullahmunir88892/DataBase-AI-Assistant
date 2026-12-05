"""Run with python -m app.database.seed. Repeated runs never duplicate rows."""
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS Customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS Products (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    price NUMERIC NOT NULL CHECK (price >= 0)
);
CREATE TABLE IF NOT EXISTS Orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES Customers(customer_id),
    order_date TEXT NOT NULL,
    order_status TEXT NOT NULL CHECK (order_status IN ('completed', 'pending', 'cancelled'))
);
CREATE TABLE IF NOT EXISTS Order_Items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES Orders(order_id),
    product_id INTEGER NOT NULL REFERENCES Products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC NOT NULL CHECK (unit_price >= 0)
);
"""

CUSTOMERS = [
    (1, "Amina Farid", "amina@example.test", "Islamabad"),
    (2, "Bilal Noor", "bilal@example.test", "Lahore"),
    (3, "Sara Mir", "sara@example.test", "Karachi"),
    (4, "Daniyal Rafi", "daniyal@example.test", "Islamabad"),
    (5, "Hina Kaleem", "hina@example.test", "Lahore"),
    (6, "Omar Saif", "omar@example.test", "Rawalpindi"),
    (7, "Zara Adeel", "zara@example.test", "Islamabad"),
    (8, "Rehan Ali", "rehan@example.test", "Karachi"),
]
PRODUCTS = [
    (1, "Wireless Mouse", "Electronics", 2500),
    (2, "Mechanical Keyboard", "Electronics", 8500),
    (3, "USB-C Hub", "Electronics", 4500),
    (4, "Notebook Set", "Stationery", 1200),
    (5, "Desk Lamp", "Home Office", 3800),
    (6, "Laptop Stand", "Home Office", 5200),
    (7, "Water Bottle", "Lifestyle", 1800),
    (8, "Travel Pouch", "Lifestyle", 1500),
]
ORDERS = [
    (1, 1, "2026-01-05", "completed"),
    (2, 2, "2026-01-12", "completed"),
    (3, 3, "2026-01-20", "cancelled"),
    (4, 1, "2026-02-03", "completed"),
    (5, 4, "2026-02-14", "completed"),
    (6, 5, "2026-02-18", "pending"),
    (7, 6, "2026-03-02", "completed"),
    (8, 2, "2026-03-11", "completed"),
    (9, 1, "2026-03-20", "completed"),
    (10, 7, "2026-03-25", "completed"),
]
ITEMS = [
    (1, 1, 1, 2, 2500), (2, 1, 4, 1, 1200),
    (3, 2, 2, 1, 8500), (4, 2, 3, 1, 4500),
    (5, 3, 6, 1, 5200), (6, 3, 7, 2, 1800),
    (7, 4, 5, 1, 3800), (8, 4, 4, 2, 1200),
    (9, 5, 6, 1, 5000), (10, 5, 1, 1, 2400),
    (11, 6, 2, 1, 8500), (12, 6, 7, 1, 1800),
    (13, 7, 3, 2, 4500), (14, 7, 4, 3, 1100),
    (15, 8, 2, 2, 8000), (16, 8, 5, 1, 3800),
    (17, 9, 6, 1, 5200), (18, 9, 7, 2, 1800),
    (19, 10, 1, 1, 2500), (20, 10, 4, 2, 1200),
]


def initialize_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        for table, rows in [("Customers", CUSTOMERS), ("Products", PRODUCTS),
                            ("Orders", ORDERS), ("Order_Items", ITEMS)]:
            placeholders = ",".join("?" for _ in rows[0])
            connection.executemany(
                f'INSERT INTO "{table}" VALUES ({placeholders}) ON CONFLICT DO NOTHING', rows
            )


if __name__ == "__main__":
    from app.config import get_settings
    initialize_database(get_settings().database_path)
    print("store.db initialized: 4 tables, 46 fictional seed records (idempotent).")
