from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=2000)
    history: list[ConversationTurn] = Field(default_factory=list, max_length=12)


class QueryResult(BaseModel):
    sql: str
    columns: list[str]
    rows: list[list[str | int | float | None]]
    row_count: int
    truncated: bool = False


class ToolExecution(BaseModel):
    name: str
    status: Literal["success", "error"]
    detail: str
    duration_ms: int


class AskResponse(BaseModel):
    answer: str
    model: str
    sql: str | None = None
    results: list[QueryResult] = Field(default_factory=list)
    tool_executions: list[ToolExecution] = Field(default_factory=list)
