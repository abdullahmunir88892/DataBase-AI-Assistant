from app.agent.tools import build_tools
from app.database.db import execute_readonly, inspect_schema


def test_schema_inspection(db_path):
    schema = inspect_schema(db_path)
    assert len(schema["tables"]) == 4
    assert schema["tables"][0]["columns"][0]["primary_key"]
    assert len(schema["tables"][3]["foreign_keys"]) == 2
    assert schema["currency"] == "PKR"


def test_select_and_cte(db_path):
    result = execute_readonly(db_path, "WITH counts AS (SELECT COUNT(*) AS total FROM Customers) SELECT total FROM counts")
    assert result["columns"] == ["total"]
    assert result["rows"] == [[8]]
    assert not result["truncated"]


def test_row_limit(db_path):
    result = execute_readonly(db_path, "SELECT a.name FROM Customers a CROSS JOIN Customers b CROSS JOIN Customers c")
    assert len(result["rows"]) == result["row_count"] == 100
    assert result["truncated"]


def test_tool_error_is_returned_to_model(settings):
    inspect, execute = build_tools(settings)
    assert len(inspect.invoke({})["tables"]) == 4
    assert "error" in execute.invoke({"sql": "DELETE FROM Customers"})
    assert "error" in execute.invoke({"sql": "SELECT nonexistent FROM Customers"})


def test_empty_result(db_path):
    result = execute_readonly(db_path, "SELECT name FROM Customers WHERE customer_id=999")
    assert result["rows"] == []
    assert result["columns"] == ["name"]
