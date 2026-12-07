from datetime import datetime

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main
from agent.report import render


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, id):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


async def test_run(session):
    replies = [
        call("open_page", {"path": "/", "device": "phone"}, "1"),
        call("click", {"name": "Download all"}, "2"),
        call(
            "report_issue",
            {
                "severity": "medium",
                "title": "Download all does nothing",
                "detail": "Clicking it shows no download and no message.",
                "fix": "Start the download or say why it can't.",
            },
            "3",
        ),
        AIMessage(content="The home page loads but Download all is dead."),
    ]
    site = {"name": "SnapTest", "about": "A test site."}
    summary = await main.run(site, "/", "Sell.", session, StubModel(messages=iter(replies)))
    assert summary == "The home page loads but Download all is dead."
    issue = next(f for f in session.findings if f.source == "agent")
    assert (issue.page, issue.device, issue.title) == ("/", "phone", "Download all does nothing")
    report = render(
        "SnapTest", session.findings, "http://test", datetime(2026, 1, 1), {"/": summary}, []
    )
    assert "### Download all does nothing" in report
    assert "(agent)" in report


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
