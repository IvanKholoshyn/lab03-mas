"""LLM-агенти системи. Модель передається параметром: у тестах її підміняють."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm

from .schemas import Answers, Conflicts, Questions, Verdict

LANGUAGE = "Write all text values in Ukrainian."


def _stakeholder(model: BaseLlm | str, name: str, persona: str, key: str) -> Agent:
    return Agent(
        name=name,
        model=model,
        description=f"Simulates the {persona.lower()} at the interview.",
        instruction=f"""
You simulate the {persona} of the system at a requirements interview.
Feature: {{request}}
The interview questions are given as input. Answer from your own point of view
only: give 4-6 short statements about what you need, each with the number of the
question it answers. Keep your own interests; do not try to please other roles.
{LANGUAGE}
""",
        output_schema=Answers,
        output_key=key,
    )


def build_agents(model: BaseLlm | str) -> dict[str, Agent]:
    designer = Agent(
        name="question_designer",
        model=model,
        description="Prepares open interview questions.",
        instruction=f"""
You design interview questions for requirements elicitation.
Write 5-8 OPEN questions about the feature: users, goals, scenarios, errors,
constraints, data and security. An open question starts with words like
"Як", "Що", "Які", "Чому", "Коли", "Хто" and can not be answered
with yes or no. Never start a question with "Чи". Every question ends with "?".
Feedback from the previous attempt (empty on the first one): {{feedback?}}
{LANGUAGE}
""",
        output_schema=Questions,
        output_key="questions",
    )
    user = _stakeholder(model, "user_stakeholder", "END USER", "user_answers")
    customer = _stakeholder(model, "customer_stakeholder", "BUSINESS CUSTOMER (the organisation that owns and pays for the system, not a user of it; cares about cost, deadlines, strict business rules, control and legal limits)",
                            "customer_answers")
    detector = Agent(
        name="conflict_detector",
        model=model,
        description="Finds contradictions between stakeholder statements.",
        instruction=f"""
You detect conflicts between requirements.
Statements with identifiers (U = end user, C = business customer):
{{statements}}
List at most 5 real contradictions or incompatible priorities. Every conflict
must reference exactly two different identifiers from the list above. If there
are no conflicts, return an empty list. Do not invent statements.
Feedback about your previous answer (may be empty): {{conflict_feedback?}}
{LANGUAGE}
""",
        output_schema=Conflicts,
        output_key="conflicts",
    )
    lead = Agent(
        name="analyst_lead",
        model=model,
        description="Accepts the interview plan or sends it back.",
        instruction=f"""
You are the lead analyst. Decide whether the interview plan is ready.
Feature: {{request}}
Questions: {{questions}}
Statements:
{{statements}}
Conflicts: {{conflicts}}
Return APPROVE if the questions cover users, scenarios, errors, constraints and
security. Otherwise return REVISE with at most 4 specific comments for the
question designer. In both cases give 1-4 follow-up questions that help to
resolve the conflicts.
{LANGUAGE}
""",
        output_schema=Verdict,
        output_key="verdict",
    )
    return {"designer": designer, "user": user, "customer": customer,
            "detector": detector, "lead": lead}
