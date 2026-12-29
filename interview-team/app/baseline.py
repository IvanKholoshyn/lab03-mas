"""Базова лінія: один агент виконує роботу всієї команди за один виклик."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm
from pydantic import BaseModel

from .agents import LANGUAGE
from .schemas import Answers, Conflicts, Questions, Verdict


class SoloResult(BaseModel):
    questions: Questions
    user_answers: Answers
    customer_answers: Answers
    conflicts: Conflicts
    verdict: Verdict


def build_solo_agent(model: BaseLlm | str) -> Agent:
    return Agent(
        name="solo",
        model=model,
        instruction=f"""
You prepare a requirements interview alone. For the feature description:
1) write 5-8 OPEN interview questions (never start with "Чи", end with "?");
2) simulate the END USER: 4-6 statements, each with the question number;
3) simulate the BUSINESS CUSTOMER: 4-6 statements, each with the question number;
4) list conflicts between statements; refer to user statements as U1, U2, ...
   and customer statements as C1, C2, ... in the order you wrote them;
5) as the lead analyst give a decision, comments and 1-4 follow-up questions.
{LANGUAGE}
""",
        output_schema=SoloResult,
        output_key="solo",
    )
