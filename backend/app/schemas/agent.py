from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ToolTrace(BaseModel):
    name: str
    arguments: dict
    success: bool
    error: str | None = None


class AgentAnswer(BaseModel):
    """Structured answer Gemini must return after tools have run."""

    answer: str
    cited_job_ids: list[int] = Field(default_factory=list)


class ChatResponse(BaseModel):
    answer: str
    cited_job_ids: list[int]
    tool_trace: list[ToolTrace]
    grounding_warnings: list[str]
    structured_output_valid: bool
    retrieved_job_ids: list[int]
