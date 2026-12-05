import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.errors import AssistantError, provider_error
from app.agent.graph import DatabaseAssistant, create_model
from app.api.schemas import AskRequest, ConversationTurn


class FakeModel:
    """Only model responses are mocked; LangGraph and SQLite execute for real."""
    def __init__(self, responses):
        self.responses = iter(responses)
        self.inputs = []
        self.bound_names = []

    def bind_tools(self, tools, **kwargs):
        self.bound_names = [tool.name for tool in tools]
        return self

    def invoke(self, messages):
        self.inputs.append(messages)
        result = next(self.responses)
        if isinstance(result, Exception):
            raise result
        return result


def call(name, args=None, call_id="call-1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args or {}, "id": call_id}])


def test_real_graph_tool_cycle_and_followup(settings):
    model = FakeModel([call("inspect_database"),
                       call("execute_sql", {"sql": "SELECT COUNT(*) AS total FROM Customers"}, "call-2"),
                       AIMessage(content="There are 8 customers.")])
    response = DatabaseAssistant(settings, model).ask(AskRequest(question="How many are there?", history=[
        ConversationTurn(role="user", content="Tell me about customers."),
        ConversationTurn(role="assistant", content="What would you like to know?")]))
    assert response.results[0].rows == [[8]]
    assert response.answer == "There are 8 customers."
    assert [trace.name for trace in response.tool_executions] == ["inspect_database", "execute_sql"]
    assert model.bound_names == ["inspect_database", "execute_sql"]
    assert isinstance(model.inputs[0][1], HumanMessage)
    tool_messages = [m for m in model.inputs[-1] if isinstance(m, ToolMessage)]
    assert json.loads(tool_messages[-1].content)["rows"] == [[8]]


def test_bad_sql_can_be_corrected(settings):
    model = FakeModel([call("execute_sql", {"sql": "DELETE FROM Customers"}),
                       call("execute_sql", {"sql": "SELECT COUNT(*) FROM Customers"}, "call-2"),
                       AIMessage(content="There are 8 customers.")])
    response = DatabaseAssistant(settings, model).ask(AskRequest(question="Count customers"))
    assert [trace.status for trace in response.tool_executions] == ["error", "success"]
    assert response.results[0].rows == [[8]]


def test_iteration_limit(settings):
    settings.max_tool_rounds = 2
    model = FakeModel([call("inspect_database", call_id=str(i)) for i in range(3)])
    with pytest.raises(AssistantError, match="iteration limit"):
        DatabaseAssistant(settings, model).ask(AskRequest(question="Loop"))
    assert len(model.inputs) == 3


def test_unavailable_gemini_is_safe(settings):
    model = FakeModel([RuntimeError("network failed with private-key-value")])
    with pytest.raises(AssistantError) as caught:
        DatabaseAssistant(settings, model).ask(AskRequest(question="Count"))
    assert caught.value.code == "gemini_unavailable"
    assert "private-key-value" not in str(caught.value)


def test_missing_credentials(settings):
    with pytest.raises(AssistantError, match="Set GEMINI_MODEL"):
        create_model(settings)


@pytest.mark.parametrize("message,code", [
    ("429 RESOURCE_EXHAUSTED", "gemini_rate_limit"),
    ("API_KEY_INVALID", "gemini_authentication"),
    ("404 NOT_FOUND", "gemini_model_unavailable"),
    ("400 INVALID_ARGUMENT", "gemini_configuration"),
    ("request timed out", "gemini_timeout"),
    ("503 UNAVAILABLE high demand", "gemini_service_busy"),
])
def test_provider_error_categories(message, code):
    assert provider_error(RuntimeError(message)).code == code


def test_model_must_call_a_tool(settings):
    with pytest.raises(AssistantError, match="function call"):
        DatabaseAssistant(settings, FakeModel([AIMessage(content="8")])).ask(AskRequest(question="Count"))
