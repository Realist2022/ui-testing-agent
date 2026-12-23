"""The UI testing agent."""

import os
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from agent.browser import Session
from agent.privacy import sanitize_url
from agent.report import Finding, Usage

load_dotenv(override=True)

CHECKLIST = Path(__file__).parent.parent / "context" / "testing_checklist.md"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
STEP_LIMIT = 80
SYSTEM_PROMPT = """You are a UI tester for the website {name}. {about}

Test the page you are given like a careful first-time visitor and a QA engineer:
1. Open it on desktop, then on phone, with open_page.
2. Read it, and try what a visitor would: the main buttons and links, menus, carousels, modals
   and forms. Fill forms with test data. Writes are blocked, so a submit won't go through; say
   whether the page tells the visitor what happened.
3. Call report_issue once for each real problem you find against the checklist below. Say what
   you saw and what to change.

The automatic checks already report errors in the console, failed requests, broken links and
images, missing alt text, unlabelled fields, sideways scrolling, small tap targets and
buttons that do nothing when clicked, so don't report those again. Don't report a problem you aren't sure of.

When you're done, reply with a two-sentence summary of the page for the site's owner.

{checklist}"""


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def tools(session: Session) -> list:
    """The browser tools, bound to one session."""

    @tool
    async def open_page(path: str, device: Literal["desktop", "phone"]) -> str:
        """Open a page of the site, such as / or /about, on a desktop or phone screen."""
        return await session.open(path, device)

    @tool
    async def click(name: str) -> str:
        """Click the button or link with this name, or the element showing exactly this text."""
        return await session.click(name)

    @tool
    async def fill(field: str, value: str) -> str:
        """Type a value into the form field with this label or placeholder."""
        return await session.fill(field, value)

    @tool
    async def report_issue(
        severity: Literal["high", "medium", "low"],
        title: str,
        detail: str,
        fix: str,
        element: Annotated[str, "Optional: the button, field or section involved"] = "",
        steps: Annotated[str, "Optional: how to make it happen, as short numbered steps"] = "",
    ) -> str:
        """Record a problem on the current page: a short title, what you saw, and what to change."""
        session.findings.append(
            Finding(
                session.path,
                session.device,
                severity,
                title,
                detail,
                fix,
                source="agent",
                browser=session.engine,
                viewport=session.viewport,
                element=element,
                steps=steps,
            )
        )
        return "Recorded."

    return [open_page, click, fill, report_issue]


def add_usage(usage: Usage, messages: list) -> None:
    """Add up the tokens in the model's replies, and the cost OpenRouter reported for them."""
    for message in messages:
        if not isinstance(message, AIMessage):
            continue
        if message.usage_metadata:
            usage.input_tokens += message.usage_metadata["input_tokens"]
            usage.output_tokens += message.usage_metadata["output_tokens"]
        usage.cost_usd += message.response_metadata.get("token_usage", {}).get("cost") or 0


async def run(
    site: dict,
    path: str,
    goal: str,
    session: Session,
    llm: BaseChatModel | None = None,
    usage: Usage | None = None,
) -> str:
    """Test one page of a site and return the agent's summary. Its issues go in session.findings,
    and what the model used is added to usage."""
    prompt = SYSTEM_PROMPT.format(
        name=site["name"], about=site["about"], checklist=CHECKLIST.read_text(encoding="utf-8")
    )
    agent = create_agent(llm or model(), tools=tools(session), system_prompt=prompt)
    result = await agent.ainvoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"Test the page {sanitize_url(path)}. It should: {goal}",
                }
            ]
        },
        config={"recursion_limit": STEP_LIMIT},
    )
    if usage is not None:
        add_usage(usage, result["messages"])
    return sanitize_url(result["messages"][-1].text)
