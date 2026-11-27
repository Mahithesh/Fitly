from types import SimpleNamespace

from app.agent.runner import _list_on_lines, run_agent
from app.agent.tools import ToolExecutor


def test_one_line_markdown_list_is_split_into_lines():
    text = "Two jobs: * **Data Analyst** · Pune - uses SQL. * **BI Intern** · Remote - well-paid."
    assert _list_on_lines(text) == (
        "Two jobs:\n* **Data Analyst** · Pune - uses SQL.\n* **BI Intern** · Remote - well-paid."
    )


def test_tools_read_the_database_and_reject_bad_arguments(client):
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        executor = ToolExecutor(db, client.app.state.index)
        found = executor.run("get_job_details", {"job_id": 13})
        rejected = executor.run("search_jobs", {"query": "", "limit": 5})
        bad_ranking = executor.run("search_jobs", {"query": "nurse", "ranking": "random"})
        missing = executor.run("get_job_details", {"job_id": 99999})
        unknown = executor.run("not_a_tool", {})
    finally:
        db.close()

    assert found["ok"] is True
    assert found["job_ids"] == [13]
    assert rejected["ok"] is False
    assert bad_ranking["ok"] is False
    assert missing["ok"] is False
    assert unknown["ok"] is False


class FakeAPIError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(f"HTTP {code}")
        self.code = code


def test_busy_model_falls_back_but_bad_requests_do_not(monkeypatch):
    from app.agent import runner

    monkeypatch.setattr(runner, "gemini_models", lambda: ["main", "backup"])
    tried = []

    def busy_then_ok(*, model, contents, config):
        tried.append(model)
        if model == "main":
            raise FakeAPIError(503)
        return "answer"

    client = SimpleNamespace(models=SimpleNamespace(generate_content=busy_then_ok))
    assert runner.generate(client, contents="hi") == "answer"
    assert tried == ["main", "backup"]

    class ReadTimeout(Exception):
        pass

    def slow_then_ok(*, model, contents, config):
        tried.append(model)
        if model == "main":
            raise ReadTimeout("The read operation timed out")
        return "answer"

    tried.clear()
    client = SimpleNamespace(models=SimpleNamespace(generate_content=slow_then_ok))
    assert runner.generate(client, contents="hi") == "answer"
    assert tried == ["main", "backup"]

    def bad_request(*, model, contents, config):
        tried.append(model)
        raise FakeAPIError(400)

    tried.clear()
    client = SimpleNamespace(models=SimpleNamespace(generate_content=bad_request))
    try:
        runner.generate(client, contents="hi")
    except FakeAPIError as exc:
        assert exc.code == 400
    assert tried == ["main"]


def test_agent_loop_executes_a_real_tool(client):
    from google.genai import types

    calls = {"count": 0}

    def generate_content(**kwargs):
        del kwargs
        calls["count"] += 1
        if calls["count"] == 1:
            call = SimpleNamespace(name="get_job_details", args={"job_id": 13})
            content = types.Content(role="model", parts=[types.Part.from_text(text="I will look it up.")])
            return SimpleNamespace(
                function_calls=[call],
                candidates=[SimpleNamespace(content=content)],
                text="",
            )
        if calls["count"] == 2:
            return SimpleNamespace(function_calls=[], candidates=[], text="draft")
        return SimpleNamespace(
            function_calls=[],
            candidates=[],
            parsed=None,
            text='{"answer":"Job id 13 is a FastAPI backend role.","cited_job_ids":[13]}',
        )

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        result = run_agent(
            db,
            client.app.state.index,
            "Tell me about job 13",
            client=fake_client,
        )
    finally:
        db.close()

    assert calls["count"] == 3
    assert result.tool_trace[0].name == "get_job_details"
    assert result.tool_trace[0].success is True
    assert 13 in result.retrieved_job_ids
    assert result.structured_output_valid is True
    assert result.cited_job_ids == [13]
    assert result.grounding_warnings == []
