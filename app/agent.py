"""Граф Google ADK: паралельне рев’ю та обмежений цикл виправлення."""
import os

from dotenv import load_dotenv
from google.adk import Context, Event, Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import format_check, gate, intake, publish, reject

load_dotenv()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")


def build_workflow(model: BaseLlm | str, kb_search=None) -> Workflow:
    def retrieve_context(ctx: Context, node_input) -> Event:
        context = kb_search("Python: рев’ю коду, критерії приймання, якість вимог") if kb_search else ""
        ctx.state["kb_context"] = context
        return Event(output="Контекст бази знань перевірено.")

    a = build_agents(model)
    reviews = JoinNode(name="join_reviews")
    return Workflow(
        name="code_review_team",
        max_concurrency=2,
        edges=[
            ("START", intake),
            (intake, {"ok": retrieve_context, "reject": reject}),
            (retrieve_context, a["author"]),
            (a["author"], format_check),
            (format_check, {"ok": (a["correctness"], a["maintainability"]),
                            "fix": a["author"], "publish": publish}),
            (a["correctness"], reviews),
            (a["maintainability"], reviews),
            (reviews, a["reviewer"], gate),
            (gate, {"revise": a["author"], "publish": publish}),
        ],
    )


def live_model() -> Gemini:
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))


root_agent = build_workflow(live_model())
app = App(root_agent=root_agent, name="app")
