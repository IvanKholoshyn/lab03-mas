"""Мультиагентна система підготовки інтерв'ю з вимог на графі ADK 2.x."""

import os
from dotenv import load_dotenv
load_dotenv()

from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import (
    collect,
    conflict_check,
    format_check,
    gate,
    intake,
    publish,
    reject,
)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def build_workflow(model: BaseLlm | str) -> Workflow:
    a = build_agents(model)
    answers = JoinNode(name="answers")      # чекає на обидві паралельні гілки
    return Workflow(
        name="interview_team",
        max_concurrency=2,                  # не більше двох агентів одночасно
        edges=[
            ("START", intake),
            (intake, {"ok": a["designer"], "reject": reject}),
            (a["designer"], format_check),
            (format_check, {"ok": (a["user"], a["customer"]), "fix": a["designer"]}),
            (a["user"], answers),
            (a["customer"], answers),
            (answers, collect, a["detector"], conflict_check),
            (conflict_check, {"ok": a["lead"], "fix": a["detector"]}),
            (a["lead"], gate),
            (gate, {"revise": a["designer"], "publish": publish}),
        ],
    )


def build_model() -> Gemini:
    return Gemini(model=MODEL,
                  retry_options=types.HttpRetryOptions(attempts=5, initial_delay=10))


root_agent = build_workflow(build_model())

app = App(root_agent=root_agent, name="app")
